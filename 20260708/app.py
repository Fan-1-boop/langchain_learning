from flask import Flask, render_template, request, jsonify, send_file, Response
from flask_cors import CORS
import json
import os
import time
import sys
import importlib.util
import tempfile
import subprocess
import uuid
import threading
import queue
import pandas as pd
import numpy as np
import datetime
import asyncio
import inspect
import re
from dotenv import load_dotenv
from algorithms.report_generation import GenericReportGenerator, ComprehensiveReport
from app_utils.data_loader import SatelliteDataLoader
from langgraph_executor import LangGraphWorkflowExecutor
from ai_assistant import SatelliteAIAssistant
from app_utils.mongodb_knowledge_base import MongoDBKnowledgeBase
from app_utils.workflow_adapter import WorkflowAdapter
from app_utils.node_schemas import get_parameters_schema
from bson.objectid import ObjectId
from MyMongoDB import satellite_db
# 加载环境变量
load_dotenv()
app = Flask(__name__)
CORS(app)


# 模拟卫星数据
SATELLITES_DATA = {
    'GEO-001': {'name': '风云四号', 'type': 'GEO', 'data': None},
    'GEO-002': {'name': '北斗-G1', 'type': 'GEO', 'data': None},
    'GEO-003': {'name': '通信卫星三号', 'type': 'GEO', 'data': None},
    'GEO-004': {'name': '高分七号', 'type': 'GEO', 'data': None},
    'LGO-001': {'name': '天宫空间站', 'type': 'LEO', 'data': None},
    'LGO-002': {'name': '星峰-124', 'type': 'LEO', 'data': None},
    'LGO-003': {'name': '海狸三号', 'type': 'LEO', 'data': None},
    'LGO-004': {'name': '环氧卫星', 'type': 'LEO', 'data': None},
    'LGO-005': {'name': '遥感二十九号', 'type': 'LEO', 'data': None},
}

# 算法映射表
ALGORITHMS = {}

# ============================================================================
# 工作流异步执行 - 进程内任务注册表（配合 SSE 推流）
# ============================================================================
WORKFLOW_TASKS = {}                 # task_id -> {queue, status, results, node_results, metrics, error, created_at}
WORKFLOW_TASKS_LOCK = threading.Lock()
WORKFLOW_TASKS_MAX = 50             # 超出后丢弃最旧任务，防止内存无限增长


def _register_task():
    """创建并登记一个新的工作流执行任务，返回 (task_id, task)"""
    task_id = uuid.uuid4().hex
    task = {
        'queue': queue.Queue(),     # 线程安全：worker 线程 + 并行分支可并发 put
        'status': 'running',        # running | complete | error
        'results': None,            # {results: {...}, metrics: {...}} —— 供 /result 返回
        'node_results': {},         # {node_id: {...cleaned...}} —— 供 /node-result 返回
        'metrics': None,
        'error': None,
        'created_at': time.time(),
    }
    with WORKFLOW_TASKS_LOCK:
        if len(WORKFLOW_TASKS) >= WORKFLOW_TASKS_MAX:
            oldest = min(WORKFLOW_TASKS, key=lambda k: WORKFLOW_TASKS[k]['created_at'])
            WORKFLOW_TASKS.pop(oldest, None)
        WORKFLOW_TASKS[task_id] = task
    return task_id, task


def _get_task(task_id):
    """按 task_id 取任务，不存在返回 None"""
    with WORKFLOW_TASKS_LOCK:
        return WORKFLOW_TASKS.get(task_id)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/satellites', methods=['GET'])
def get_satellites():
    """获取卫星列表"""
    # 将卫星数据转换为前端需要的格式
    satellites = []
    for sat_id, sat_info in SATELLITES_DATA.items():
        satellites.append({
            'id': sat_id,
            'name': sat_info['name'],
            'type': sat_info['type']
        })

    return jsonify(satellites)


@app.route('/api/workflow/save', methods=['POST'])
def save_workflow():
    """保存工作流"""
    data = request.get_json()
    workflow_name = data.get('name')
    nodes = data.get('nodes', [])
    connections = data.get('connections', [])

    # 这里可以将工作流保存到数据库或文件系统
    print(f"保存工作流: {workflow_name}, 节点数: {len(nodes)}, 连接数: {len(connections)}")

    return jsonify({'status': 'success', 'message': '工作流保存成功'})


def _extract_satellite_ids(satellite_ids, data_files):
    """从请求中解析卫星ID：优先用显式列表，否则从数据文件反推。"""
    if data_files and not satellite_ids:
        satellite_ids = list(set([f.get('satelliteId') for f in data_files if f.get('satelliteId')]))
    return satellite_ids


def _build_initial_data(satellite_ids, nodes):
    """根据工作流是否包含数据读取器节点，构建 LangGraph 的初始输入数据。"""
    has_data_reader = any(
        node.get('type') in ['datareaderclassifier', 'adataextractor', 'bdataextractor', 'cdataextractor']
        for node in nodes
    )
    print(f"🔍 工作流检查: 包含数据读取器节点 = {has_data_reader}")

    if has_data_reader:
        # 工作流包含数据读取器节点：传递所有卫星ID
        initial_data = {
            'satellite_ids': satellite_ids,
            'processing_mode': 'multi_satellite',
            'status': 'pending'
        }
        print(f"🔍 检测到数据读取器节点，使用多卫星ID模式")
    else:
        # 工作流不包含数据读取器节点：加载所有卫星数据并合并
        print(f"🔍 未检测到数据读取器节点，使用传统数据加载模式")
        all_satellite_data = []
        for satellite_id in satellite_ids:
            data_loader = SatelliteDataLoader()
            satellite_data = data_loader.load_data(satellite_id)
            if satellite_data:
                all_satellite_data.append(satellite_data)
        initial_data = {
            'satellite_ids': satellite_ids,
            'data': all_satellite_data,
            'status': 'success' if all_satellite_data else 'error'
        }
    return initial_data


def _compute_metrics(result, nodes, connections, satellite_ids, elapsed_seconds):
    """统计实验指标，返回 (metrics, overall_success)。"""
    task_completion_time_seconds = round(elapsed_seconds, 3)
    agent_interactions = len(connections)  # 基础交互数 = DAG边数

    # 工作流步骤数 = 实际执行的节点数
    workflow_steps = len(result) if isinstance(result, dict) else len(nodes)

    # 统计每个节点的成功/失败/错误状态
    node_statuses = {}
    success_count = 0
    error_count = 0
    for node_id, node_result in result.items():
        if isinstance(node_result, dict):
            exec_status = node_result.get('execute_status', 'unknown')
            node_statuses[node_id] = exec_status
            if exec_status == 'success':
                success_count += 1
            else:
                error_count += 1

    # 统计多输入节点内部的交互次数（扇入 > 1 的节点产生额外交互）
    additional_interactions = 0
    for node_id in result:
        node = next((n for n in nodes if n['id'] == node_id), None)
        if node and isinstance(result[node_id], dict):
            inner = result[node_id].get('result', {})
            if isinstance(inner, dict):
                input_count = inner.get('input_count', 0)
                if input_count > 1:
                    additional_interactions += (input_count - 1)
                errors = inner.get('errors', [])
                if errors:
                    additional_interactions += len(errors)

    total_agent_interactions = agent_interactions + additional_interactions
    overall_success = (error_count == 0 and success_count > 0)

    metrics = {
        'task_completion_time_seconds': task_completion_time_seconds,
        'workflow_steps': workflow_steps,
        'planned_steps': len(nodes),
        'agent_interactions': total_agent_interactions,
        'base_interactions': agent_interactions,
        'additional_interactions': additional_interactions,
        'success': overall_success,
        'success_count': success_count,
        'error_count': error_count,
        'node_statuses': node_statuses,
        'satellite_count': len(satellite_ids)
    }

    print(f"\n📊 ========== 实验指标汇总 ==========")
    print(f"  任务完成时间: {task_completion_time_seconds}s")
    print(f"  工作流步骤数: {workflow_steps} (规划: {len(nodes)}个节点)")
    print(f"  Agent交互次数: {total_agent_interactions} (基础: {agent_interactions}, 额外: {additional_interactions})")
    print(f"  执行结果: {'成功' if overall_success else '失败'} (成功节点: {success_count}, 失败节点: {error_count})")
    print(f"  各节点状态: {node_statuses}")
    print(f"📊 ==========================================\n")

    return metrics, overall_success


@app.route('/api/workflow/execute', methods=['POST'])
def execute_workflow():
    """执行工作流 - 单次执行多卫星数据（同步阻塞，保留作为回退）"""
    data = request.get_json()
    # 支持两种方式：直接传递卫星ID列表，或通过数据文件传递
    satellite_ids = data.get('satellite_ids', [])  # 卫星ID列表
    data_files = data.get('data_files', [])  # 数据文件列表
    workflow_name = data.get('name')
    nodes = data.get('nodes', [])
    connections = data.get('connections', [])
    node_parameters = data.get('node_parameters', {})  # 各节点参数 {node_id: {...}}

    print(f"\n📡 工作流执行调试信息")
    print(f"选中的卫星ID列表: {satellite_ids}")
    print(f"数据文件列表: {data_files}")
    print(f"工作流名称: {workflow_name}")
    print(f"节点数量: {len(nodes)}")
    print(f"连接数量: {len(connections)}")

    # 如果通过数据文件传递，从数据文件中提取卫星ID
    satellite_ids = _extract_satellite_ids(satellite_ids, data_files)
    if data_files:
        print(f"从数据文件中提取的卫星ID列表: {satellite_ids}")

    if not satellite_ids:
        return jsonify({'status': 'error', 'message': '请选择卫星或数据文件'})

    # 检查工作流是否有节点
    if not nodes:
        return jsonify({'status': 'error', 'message': '工作流没有节点'})

    # ========== 保存请求变量用于异常处理 ==========
    _request_nodes = nodes
    _request_connections = connections
    execution_start_time = time.time()

    try:
        # 准备初始数据
        initial_data = _build_initial_data(satellite_ids, nodes)

        # 执行工作流（只执行一次）—— 使用 LangGraph 执行引擎
        executor = LangGraphWorkflowExecutor(ALGORITHMS)
        result = executor.execute(initial_data, nodes, connections, parameters=node_parameters)

        # 实验指标统计
        metrics, overall_success = _compute_metrics(
            result, nodes, connections, satellite_ids, time.time() - execution_start_time
        )

        # 添加数据清理函数调用
        cleaned_result = clean_json_data(result)

        # 构建响应（含实验指标）
        return jsonify({
            'status': 'success' if overall_success else 'partial_success',
            'message': f'工作流执行完成，共处理 {len(satellite_ids)} 颗卫星',
            'metrics': metrics,
            'results': {
                'satellite_count': len(satellite_ids),
                'satellite_ids': satellite_ids,
                'workflow_result': cleaned_result,
                'processing_mode': 'multi_satellite_single_execution'
            }
        })

    except Exception as e:
        print(f"[DEBUG] execute_workflow 发生异常: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'工作流执行出错: {str(e)}',
            'metrics': {
                'task_completion_time_seconds': round(time.time() - execution_start_time, 3),
                'workflow_steps': len(_request_nodes),
                'agent_interactions': len(_request_connections),
                'success': False,
                'error_message': str(e)
            }
        })


def clean_json_data(data):
    """
    清理数据，确保可以被 JSON 序列化
    处理 NaN、Infinity 等非 JSON 标准值
    """
    import math
    
    if isinstance(data, dict):
        return {k: clean_json_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [clean_json_data(item) for item in data]
    elif isinstance(data, float):
        # 处理特殊浮点值
        if math.isnan(data):
            return None
        elif math.isinf(data):
            return None
        else:
            return data
    elif isinstance(data, (np.float32, np.float64)):
        # 处理 numpy 浮点类型
        float_val = float(data)
        if math.isnan(float_val) or math.isinf(float_val):
            return None
        return float_val
    elif isinstance(data, np.integer):
        # 处理所有numpy整数类型（int64, int32, int16, int8, uint64等）
        return int(data)
    elif isinstance(data, np.bool_):
        # 处理numpy布尔类型
        return bool(data)
    elif isinstance(data, np.generic):
        # 处理其他numpy标量类型（通用处理）
        return data.item()
    elif isinstance(data, np.ndarray):
        # 处理 numpy 数组
        return data.tolist()
    elif isinstance(data, pd.DataFrame):
        # 处理 pandas DataFrame
        return data.to_dict('records')
    elif isinstance(data, pd.Series):
        # 处理 pandas Series
        return data.tolist()
    elif isinstance(data, datetime.datetime):
        # 处理datetime对象
        return data.isoformat()
    elif isinstance(data, datetime.date):
        # 处理date对象
        return data.isoformat()
    elif isinstance(data, datetime.time):
        # 处理time对象
        return data.isoformat()
    elif isinstance(data, bytes):
        # 处理bytes对象
        return data.decode('utf-8', errors='ignore')
    else:
        # 其他类型直接返回
        return data


# ============================================================================
# 工作流异步执行 + SSE 推流（阶段 2.2 / 2.3）
# ============================================================================
def _run_workflow_task(task, satellite_ids, nodes, connections, node_parameters, workflow_name):
    """后台线程：执行工作流，逐节点推送 SSE 事件，完成后写库。"""
    q = task['queue']

    def push(event):
        try:
            q.put(event)
        except Exception as e:
            print(f"   ⚠️ 事件入队失败: {e}")

    start = time.time()
    execution_log = []
    try:
        initial_data = _build_initial_data(satellite_ids, nodes)
        executor = LangGraphWorkflowExecutor(ALGORITHMS)
        # 用 execute_with_log 同时拿到结果和执行日志（供持久化）
        result, execution_log = executor.execute_with_log(
            initial_data, nodes, connections, parameters=node_parameters, event_sink=push
        )

        metrics, overall_success = _compute_metrics(
            result, nodes, connections, satellite_ids, time.time() - start
        )
        cleaned = clean_json_data(result)

        # 先写入任务结果，再推送完成事件（保证客户端收到完成事件时 /result 已就绪）
        task['node_results'] = cleaned
        task['metrics'] = metrics
        task['results'] = {
            'results': {
                'satellite_count': len(satellite_ids),
                'satellite_ids': satellite_ids,
                'workflow_result': cleaned,
                'processing_mode': 'multi_satellite_single_execution'
            },
            'metrics': metrics
        }
        task['status'] = 'complete'

        # 持久化到 MongoDB（库故障不应影响 SSE 主流程）
        _persist_execution(task, workflow_name, satellite_ids, cleaned, metrics,
                           execution_log, 'completed' if overall_success else 'partial_success')

        q.put({
            'type': 'workflow_complete',
            'status': 'success' if overall_success else 'partial_success',
            'message': f'工作流执行完成，共处理 {len(satellite_ids)} 颗卫星',
            'timestamp': datetime.datetime.now().isoformat(),
        })
    except Exception as e:
        print(f"[DEBUG] 工作流异步执行异常: {str(e)}")
        task['status'] = 'error'
        task['error'] = str(e)
        _persist_execution(task, workflow_name, satellite_ids, task.get('node_results', {}),
                           task.get('metrics'), execution_log, 'error', error=str(e))
        q.put({
            'type': 'workflow_error',
            'status': 'error',
            'message': f'工作流执行出错: {str(e)}',
            'timestamp': datetime.datetime.now().isoformat(),
        })


def _persist_execution(task, workflow_name, satellite_ids, node_results, metrics,
                       execution_log, status, error=None):
    """将一次执行写入 MongoDB workflow_executions 集合（失败仅告警）。"""
    try:
        doc = {
            'task_id': task['task_id'],
            'workflow_name': workflow_name,
            'satellite_ids': satellite_ids,
            'node_results': node_results,
            'metrics': metrics,
            'execution_log': clean_json_data(execution_log),
            'status': status,
            'error': error,
            'created_at': datetime.datetime.now().isoformat(),
        }
        satellite_db.save_workflow_execution(doc)
        print(f"   💾 执行记录已持久化: task_id={task['task_id']}, status={status}")
    except Exception as e:
        print(f"   ⚠️ 执行记录持久化失败（不影响主流程）: {e}")


@app.route('/api/workflow/execute_async', methods=['POST'])
def execute_workflow_async():
    """异步执行工作流：立即返回 task_id，节点状态通过 SSE 推送。"""
    data = request.get_json()
    satellite_ids = data.get('satellite_ids', [])
    data_files = data.get('data_files', [])
    workflow_name = data.get('name')
    nodes = data.get('nodes', [])
    connections = data.get('connections', [])
    node_parameters = data.get('node_parameters', {})

    satellite_ids = _extract_satellite_ids(satellite_ids, data_files)
    if not satellite_ids:
        return jsonify({'status': 'error', 'message': '请选择卫星或数据文件'}), 400
    if not nodes:
        return jsonify({'status': 'error', 'message': '工作流没有节点'}), 400

    task_id, task = _register_task()
    task['task_id'] = task_id

    thread = threading.Thread(
        target=_run_workflow_task,
        args=(task, satellite_ids, nodes, connections, node_parameters, workflow_name),
        daemon=True
    )
    thread.start()

    print(f"\n🚀 工作流异步任务已启动: task_id={task_id}, 卫星={satellite_ids}, 节点数={len(nodes)}")
    return jsonify({'status': 'success', 'task_id': task_id})


@app.route('/api/workflow/stream/<task_id>', methods=['GET'])
def stream_workflow(task_id):
    """SSE 推流：逐节点推送执行状态，直到 workflow_complete/workflow_error。"""
    task = _get_task(task_id)
    if task is None:
        return jsonify({'status': 'error', 'message': '任务不存在或已过期'}), 404

    q = task['queue']

    def generate():
        try:
            while True:
                try:
                    event = q.get(timeout=15)
                except queue.Empty:
                    # 队列空闲时发送注释帧保活
                    yield ': keepalive\n\n'
                    continue
                payload = json.dumps(clean_json_data(event), ensure_ascii=False)
                yield f'data: {payload}\n\n'
                if event.get('type') in ('workflow_complete', 'workflow_error'):
                    break
        except GeneratorExit:
            # 客户端断开连接
            return
        except Exception as e:
            print(f"   ⚠️ SSE 推流异常: {e}")
            return

    headers = {
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
        'Connection': 'keep-alive',
    }
    return Response(generate(), mimetype='text/event-stream', headers=headers)


@app.route('/api/workflow/result/<task_id>', methods=['GET'])
def get_workflow_result(task_id):
    """返回一次执行的完整结果（结构与同步端点成功响应一致）。"""
    task = _get_task(task_id)
    if task is None:
        return jsonify({'status': 'error', 'message': '任务不存在或已过期'}), 404
    if task['status'] == 'running':
        return jsonify({'status': 'running', 'message': '任务尚未完成'}), 202
    if task['status'] == 'error':
        return jsonify({'status': 'error', 'message': task.get('error') or '工作流执行出错'}), 200

    metrics = task['results']['metrics']
    return jsonify({
        'status': 'success' if metrics.get('success') else 'partial_success',
        'message': '工作流执行完成',
        'metrics': metrics,
        'results': task['results']['results'],
    })


@app.route('/api/workflow/node-result/<task_id>/<node_id>', methods=['GET'])
def get_node_result(task_id, node_id):
    """返回某个节点的完整执行结果（已清理）。"""
    task = _get_task(task_id)
    if task is None:
        return jsonify({'status': 'error', 'message': '任务不存在或已过期'}), 404
    node_results = task.get('node_results') or {}
    if node_id not in node_results:
        return jsonify({'status': 'error', 'message': '节点结果不存在或尚未完成'}), 404
    return jsonify({
        'status': 'success',
        'node_id': node_id,
        'node_result': node_results[node_id],
    })


@app.route('/api/satellite/data/<satellite_id>', methods=['GET'])
def get_satellite_data(satellite_id):
    """获取卫星数据"""
    if satellite_id not in SATELLITES_DATA:
        return jsonify({'status': 'error', 'message': '卫星不存在'})

    # 这里可以返回卫星的元数据或示例数据
    return jsonify({
        'status': 'success',
        'data': SATELLITES_DATA[satellite_id]
    })


@app.route('/api/report/comprehensive', methods=['POST'])
def generate_comprehensive_report():
    """生成综合报告 - 支持多卫星"""
    data = request.get_json()
    workflow_results = data.get('workflow_results', {})
    satellite_info = data.get('satellite_info', {})  # 可以是单个卫星或多个卫星

    try:
        report_generator = ComprehensiveReport()

        # 判断是单卫星还是多卫星
        if isinstance(satellite_info, list):
            # 多卫星报告
            report = report_generator.generate_multi_satellite_report(workflow_results, satellite_info)
        else:
            # 单卫星报告
            report = report_generator.generate_comprehensive_report(workflow_results, satellite_info)

        return jsonify({
            'status': 'success',
            'report': report
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'生成报告时出错: {str(e)}'
        })


@app.route('/api/chat', methods=['POST'])
def chat_with_ai():
    """大模型对话接口"""
    try:
        data = request.get_json()
        user_message = data.get('message', '')
        satellite_info = data.get('satellite')
        workflow_info = data.get('workflow')

        if not user_message:
            return jsonify({'error': '消息不能为空'}), 400

        # 生成AI响应
        response = ai_assistant.generate_response(user_message, satellite_info, workflow_info)

        return jsonify({
            'response': response,
            'timestamp': datetime.datetime.now().isoformat(),
            'success': True
        })

    except Exception as e:
        error_msg = f"AI服务暂时不可用: {str(e)}"
        # 返回一个友好的错误消息，而不是详细的异常信息
        return jsonify({
            'response': '抱歉，AI服务暂时不可用，请稍后重试。',
            'timestamp': datetime.datetime.now().isoformat(),
            'success': False,
            'error': error_msg
        }), 500


def _sse(obj):
    """把事件对象序列化为一帧 SSE 数据。"""
    return 'data: ' + json.dumps(clean_json_data(obj), ensure_ascii=False) + '\n\n'


@app.route('/api/chat/stream', methods=['POST'])
def chat_with_ai_stream():
    """大模型对话流式接口（SSE）：逐字推送思考过程(reasoning)与答案(content)。"""
    data = request.get_json()
    user_message = data.get('message', '')
    satellite_info = data.get('satellite')
    workflow_info = data.get('workflow')
    if not user_message:
        return jsonify({'error': '消息不能为空'}), 400

    def generate():
        try:
            # 简单命令走本地处理：无 reasoning，直接吐答案
            if ai_assistant._should_use_local_response(user_message):
                ans = ai_assistant._generate_local_response(user_message, satellite_info, workflow_info)
                yield _sse({'type': 'content', 'delta': ans})
                yield _sse({'type': 'done', 'answer': ans})
                return
            # 其余调用大模型流式接口，逐 chunk 推送
            for ev in ai_assistant.stream_external_api_service(user_message, satellite_info, workflow_info):
                yield _sse(ev)
        except Exception as e:
            print(f"[DEBUG] chat_with_ai_stream 异常: {str(e)}")
            yield _sse({'type': 'error', 'message': f'AI服务暂时不可用: {str(e)}'})

    return Response(generate(), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
        'Connection': 'keep-alive',
    })


@app.route('/api/workflow/status', methods=['POST'])
def get_workflow_status():
    """获取工作流执行状态（用于大模型对话）"""
    data = request.get_json()
    satellite_id = data.get('satellite_id')

    # 这里可以返回工作流的执行状态信息
    return jsonify({
        'status': 'success',
        'satellite_id': satellite_id,
        'workflow_status': 'ready',  # 可以是 ready, running, completed, error
        'nodes_count': len(data.get('nodes', [])),
        'last_execution': datetime.datetime.now().isoformat()
    })


def identify_parallel_branches(workflow_plan):
    """识别工作流中的并行分支"""
    connections = workflow_plan.get('connections', [])
    nodes = workflow_plan.get('nodes', [])

    parallel_branches = {}

    # 按源节点分组连接
    connections_by_source = {}
    for conn in connections:
        source = conn.get('source')
        if source not in connections_by_source:
            connections_by_source[source] = []
        connections_by_source[source].append(conn)

    # 查找有多个并行输出的节点
    for source_id, conns in connections_by_source.items():
        parallel_conns = [conn for conn in conns if conn.get('type') == 'parallel']
        if len(parallel_conns) > 1:
            source_node = next((node for node in nodes if node['id'] == source_id), None)
            if source_node:
                parallel_branches[source_id] = {
                    'source_node': source_node['name'],
                    'parallel_targets': [conn['target'] for conn in parallel_conns],
                    'target_names': [
                        next((node['name'] for node in nodes if node['id'] == conn['target']), '未知节点')
                        for conn in parallel_conns
                    ],
                    'branch_count': len(parallel_conns)
                }

    return parallel_branches

@app.route('/api/workflow/auto-generate', methods=['POST'])
def auto_generate_workflow():
    """AI自动生成工作流 - 只生成不执行"""
    try:
        data = request.get_json()
        analysis_request = data.get('analysis_request', '')
        satellite_ids = data.get('satellite_ids', [])

        if not analysis_request:
            return jsonify({'status': 'error', 'message': '分析请求不能为空'})

        if not satellite_ids:
            return jsonify({'status': 'error', 'message': '请选择卫星'})

        # 验证所有卫星是否存在
        invalid_satellites = [sat_id for sat_id in satellite_ids if sat_id not in SATELLITES_DATA]
        if invalid_satellites:
            return jsonify({'status': 'error', 'message': f'卫星不存在: {", ".join(invalid_satellites)}'})

        # 使用大模型规划包含并行分支的工作流
        async def plan_parallel_workflow():
            first_satellite_id = satellite_ids[0]
            satellite_info = SATELLITES_DATA[first_satellite_id]

            # 规划包含并行分支的工作流
            workflow_plan_result = await ai_assistant.plan_workflow_with_thinking(
                analysis_request,
                satellite_info
            )

            # 识别并行分支
            parallel_branches = identify_parallel_branches(workflow_plan_result["workflow_plan"])

            # 不再执行工作流，只返回工作流计划
            return {
                "thinking_process": workflow_plan_result["thinking_process"],
                "workflow_plan": workflow_plan_result["workflow_plan"],
                "parallel_branches": parallel_branches,
                "execution_result": None  # 不再执行，所以为None
            }

        # 运行异步函数
        result = asyncio.run(plan_parallel_workflow())

        # 不再生成报告，只返回工作流计划
        return jsonify({
            'status': 'success',
            'message': f'工作流自动生成完成，共涉及 {len(satellite_ids)} 颗卫星',
            'thinking_process': result["thinking_process"],
            'workflow_plan': result["workflow_plan"],
            'parallel_branches': result["parallel_branches"],
            'execution_result': result["execution_result"],
            'final_report': None  # 不再生成报告
        })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'自动工作流生成失败: {str(e)}'
        })




# 新增获取思考过程的独立接口
@app.route('/api/workflow/thinking-process', methods=['POST'])
def get_thinking_process():
    """获取大模型思考过程（用于实时显示）"""
    data = request.get_json()
    user_input = data.get('user_input', '')
    satellite_id = data.get('satellite_id', '')

    if not user_input or not satellite_id:
        return jsonify({'status': 'error', 'message': '参数不完整'})

    # 获取卫星信息
    if satellite_id not in SATELLITES_DATA:
        return jsonify({'status': 'error', 'message': '卫星不存在'})

    satellite_info = SATELLITES_DATA[satellite_id]

    # 使用AI助手获取思考过程
    async def get_thinking():
        return await ai_assistant.get_thinking_process(user_input, satellite_info)

    try:
        thinking_process = asyncio.run(get_thinking())
        return jsonify({
            'status': 'success',
            'thinking_process': thinking_process
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取思考过程失败: {str(e)}'
        })


@app.route('/api/satellite/save', methods=['POST'])
def save_satellite():
    """保存卫星数据（支持多文件上传）"""
    try:
        data = request.get_json()
        
        # 提取卫星元数据
        satellite_metadata = {
            'satellite_id': data.get('id'),
            'name': data.get('name'),
            'type': data.get('type', 'GEO'),
            'description': data.get('description', ''),
            'orbit_type': '地球同步轨道' if data.get('type') == 'GEO' else '低地球轨道',
            'status': 'active',
            'created_at': datetime.datetime.now(),
            'updated_at': datetime.datetime.now()
        }
        
        # 验证必要字段
        if not satellite_metadata['satellite_id'] or not satellite_metadata['name']:
            return jsonify({
                'status': 'error',
                'message': '卫星ID和名称不能为空'
            })
        
        # 检查是否已存在（编辑时）
        original_id = data.get('originalId')
        if original_id and original_id != satellite_metadata['satellite_id']:
            # 如果ID改变了，删除旧的
            satellite_db.delete_satellite(original_id)
        
        # 保存卫星元数据到MongoDB
        result = satellite_db.save_satellites([satellite_metadata])
        
        # 处理批量数据文件
        data_files = data.get('dataFiles', [])
        print(f"📁 收到 {len(data_files)} 个数据文件")
        for idx, file_info in enumerate(data_files):
            print(f"  文件 {idx+1}: {file_info.get('filename', 'unknown')}, 类型: {file_info.get('data_type', 'A')}, 数据长度: {len(file_info.get('csvData', ''))}")
            if file_info.get('csvData'):
                print(f"    正在保存到数据库...")
                success = satellite_db.save_satellite_data_file(
                    satellite_metadata['satellite_id'],
                    file_info['csvData'],
                    file_info.get('data_type', 'A'),
                    file_info.get('filename', 'unknown.csv')
                )
                print(f"    保存结果: {'成功' if success else '失败'}")
            else:
                print(f"    警告: 文件没有csvData字段")
        
        # 更新内存中的卫星数据
        update_satellites_from_database()
        
        # 获取卫星的完整信息（包括数据文件）
        satellite_info = satellite_db.get_satellite_by_id(satellite_metadata['satellite_id'])
        data_files = satellite_db.get_satellite_data_files(satellite_metadata['satellite_id'])
        
        return jsonify({
            'status': 'success',
            'message': '卫星数据保存成功',
            'satellite': {
                'id': satellite_metadata['satellite_id'],
                'name': satellite_metadata['name'],
                'type': satellite_metadata['type'],
                'description': satellite_metadata['description'],
                'dataFiles': data_files  # 返回数据文件列表
            }
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'保存卫星数据失败: {str(e)}'
        })




@app.route('/api/satellite/export/<satellite_id>')
def export_satellite_data(satellite_id):
    """导出卫星数据为CSV"""
    try:
        # 获取卫星数据
        csv_data = satellite_db.get_satellite_csv_data(satellite_id)

        if not csv_data:
            return jsonify({
                'status': 'error',
                'message': '未找到卫星数据'
            }), 404

        # 转换为DataFrame
        import pandas as pd
        df = pd.DataFrame(csv_data)

        # 生成CSV内容
        csv_content = df.to_csv(index=False, encoding='utf-8-sig')

        # 创建响应
        from flask import Response
        response = Response(
            csv_content,
            mimetype="text/csv",
            headers={
                "Content-Disposition": f"attachment;filename={satellite_id}_data.csv",
                "Content-Type": "text/csv; charset=utf-8-sig"
            }
        )

        return response

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'导出卫星数据失败: {str(e)}'
        }), 500


@app.route('/api/satellite/delete/<satellite_id>', methods=['DELETE'])
def delete_satellite(satellite_id):
    """删除卫星及其数据"""
    try:
        # 删除卫星元数据
        result = satellite_db.delete_satellite(satellite_id)

        if result:
            # 删除卫星CSV数据
            satellite_db.delete_satellite_csv_data(satellite_id)

            # 更新内存中的卫星数据
            update_satellites_from_database()

            return jsonify({
                'status': 'success',
                'message': f'卫星 {satellite_id} 已删除'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'卫星 {satellite_id} 不存在'
            })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'删除卫星失败: {str(e)}'
        })


@app.route('/api/satellite/update/<satellite_id>', methods=['POST'])
def update_satellite(satellite_id):
    """更新卫星信息"""
    try:
        data = request.json
        update_data = {
            'name': data.get('name'),
            'type': data.get('type'),
            'description': data.get('description'),
            'orbit_type': '地球同步轨道' if data.get('type') == 'GEO' else '低地球轨道',
            'updated_at': datetime.datetime.now()
        }

        # 移除空值
        update_data = {k: v for k, v in update_data.items() if v is not None}

        result = satellite_db.update_satellite(satellite_id, update_data)

        if result:
            # 更新内存中的卫星数据
            update_satellites_from_database()
            return jsonify({
                'status': 'success',
                'message': f'卫星 {satellite_id} 已更新'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'卫星 {satellite_id} 不存在'
            })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'更新卫星失败: {str(e)}'
        })


@app.route('/api/satellite/details/<satellite_id>', methods=['GET'])
def get_satellite_details(satellite_id):
    """获取卫星详细信息"""
    try:
        # 获取卫星元数据
        satellite = satellite_db.get_satellite_by_id(satellite_id)

        if not satellite:
            return jsonify({
                'status': 'error',
                'message': f'卫星 {satellite_id} 不存在'
            }), 404

        # 获取CSV数据统计信息
        csv_data = satellite_db.get_satellite_csv_data(satellite_id)
        data_stats = {}

        if csv_data:
            import pandas as pd
            df = pd.DataFrame(csv_data)
            data_stats = {
                'record_count': len(df),
                'column_count': len(df.columns),
                'columns': list(df.columns),
                'data_range': {
                    'start': df.iloc[0]['时间'] if '时间' in df.columns else '未知',
                    'end': df.iloc[-1]['时间'] if '时间' in df.columns else '未知'
                }
            }

        return jsonify({
            'status': 'success',
            'satellite': satellite,
            'data_stats': data_stats
        })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取卫星详情失败: {str(e)}'
        })


@app.route('/api/satellite/list', methods=['GET'])
def get_satellite_list():
    """获取卫星列表（从数据库），包含数据文件"""
    try:
        # 添加调试日志
        app.logger.info('开始获取卫星列表...')
        
        satellites = satellite_db.get_all_satellites()
        app.logger.info(f'从数据库获取到 {len(satellites)} 颗卫星')

        # 转换为前端需要的格式，并为每个卫星获取数据文件
        formatted_satellites = []
        for sat in satellites:
            # 获取卫星的数据文件列表
            data_files = satellite_db.get_satellite_data_files(sat['satellite_id'])
            
            formatted_satellites.append({
                'id': sat['satellite_id'],
                'name': sat['name'],
                'type': sat['type'],
                'description': sat.get('description', ''),
                'orbit_type': sat.get('orbit_type', ''),
                'status': sat.get('status', 'active'),
                'dataFiles': data_files  # 添加数据文件列表
            })

        app.logger.info('卫星列表转换完成，包含数据文件')
        return jsonify({
            'status': 'success',
            'satellites': formatted_satellites
        })

    except Exception as e:
        app.logger.error(f'获取卫星列表失败: {str(e)}', exc_info=True)
        return jsonify({
            'status': 'error',
            'message': f'获取卫星列表失败: {str(e)}',
            'satellites': []  # 明确返回空数组，避免前端解析错误
        }), 500


def update_satellites_from_database():
    """从数据库更新内存中的卫星数据"""
    try:
        satellites = satellite_db.get_all_satellites()

        # 清空现有数据
        SATELLITES_DATA.clear()

        # 重新填充数据
        for sat in satellites:
            SATELLITES_DATA[sat['satellite_id']] = {
                'name': sat['name'],
                'type': sat['type'],
                'data': None,
                'description': sat.get('description', ''),
                'orbit_type': sat.get('orbit_type', ''),
                'status': sat.get('status', 'active')
            }

    except Exception as e:
        print(f"更新卫星数据失败: {e}")


# 在应用启动时初始化数据库中的卫星数据
def initialize_satellite_data():
    """初始化卫星数据"""
    try:
        # 检查数据库中是否有卫星数据
        existing_satellites = satellite_db.get_all_satellites()

        if not existing_satellites:
            # 将默认卫星数据保存到数据库
            default_satellites = []
            for sat_id, sat_info in SATELLITES_DATA.items():
                default_satellites.append({
                    'satellite_id': sat_id,
                    'name': sat_info['name'],
                    'type': sat_info['type'],
                    'description': sat_info.get('description', ''),
                    'orbit_type': sat_info.get('orbit_type', ''),
                    'status': 'active',
                    'created_at': datetime.datetime.now(),
                    'updated_at': datetime.datetime.now()
                })

            satellite_db.save_satellites(default_satellites)
            print("默认卫星数据已保存到数据库")
        else:
            # 从数据库更新内存数据
            update_satellites_from_database()
            print("卫星数据已从数据库加载")

    except Exception as e:
        print(f"初始化卫星数据失败: {e}")




def resolve_cn_name(algo_class):
    """解析算法的中文显示名与描述。

    优先级：NAME 类属性（BaseSkill 新节点）> 类 docstring 首行 >
            模块 docstring 首行（max_min/daily_max_min/image_analysis 的中文在模块级）> 英文类名。
    返回 (name, description)。
    """
    class_name = algo_class.__name__
    # 1) BaseSkill 风格类属性
    name = (getattr(algo_class, 'NAME', '') or '').strip()
    desc = (getattr(algo_class, 'DESCRIPTION', '') or '').strip()

    # 2) 类 docstring 首行
    if not name:
        cls_doc = (algo_class.__doc__ or '').strip()
        if cls_doc:
            name = cls_doc.splitlines()[0].strip()
            if not desc:
                desc = cls_doc.splitlines()[0].strip()

    # 3) 模块 docstring 首行（类无 docstring 时）
    if not name:
        mod = sys.modules.get(algo_class.__module__)
        mod_doc = (getattr(mod, '__doc__', '') or '').strip() if mod else ''
        if mod_doc:
            name = mod_doc.splitlines()[0].strip()
            if not desc:
                desc = mod_doc.splitlines()[0].strip()

    # 4) 兜底英文类名
    if not name:
        name = class_name
    if not desc:
        desc = name

    # 名称只取简洁主体（破折号/冒号前），完整说明留给 description
    short = re.split(r'\s*[-—:：]\s*', name, maxsplit=1)
    if len(short) > 1 and short[0].strip():
        if desc == name:
            desc = name           # 描述保留完整原文
        name = short[0].strip()
    return name, desc


@app.route('/api/nodes/list', methods=['GET'])
def list_nodes():
    """获取算法节点列表"""
    try:
        # 从数据库获取节点列表
        nodes = satellite_db.get_all_node_algorithms()
        
        # 获取所有动态加载的算法
        dynamic_algorithms = {}
        for algo_type, algo_class in ALGORITHMS.items():
            # 排除硬编码的算法
            hardcoded_types = ['data-analysis', 'data-standardization', 'trend-analysis', 
                              'correlation-analysis', 'anomaly-detection', 'performance-evaluation',
                              'report-daily', 'report-anomaly']
            
            if algo_type not in hardcoded_types:
                # 从类中获取信息
                class_name = algo_class.__name__
                module_name = algo_class.__module__
                cn_name, cn_desc = resolve_cn_name(algo_class)

                dynamic_algorithms[algo_type] = {
                    'node_id': f'{algo_type}-dynamic',
                    'name': cn_name,
                    'type': algo_type,
                    'description': cn_desc,
                    'dependencies': 'pandas\nnumpy',
                    'parameters': [],
                    'parameters_schema': get_parameters_schema(algo_type, algo_class),
                    'script_file': f'{module_name.replace(".", "/")}.py',
                    'status': 'active',
                    'is_dynamic': True
                }

        # 合并数据库中的节点和动态算法
        existing_types = {node['type'] for node in nodes}
        for algo_type, algo_info in dynamic_algorithms.items():
            if algo_type not in existing_types:
                nodes.append(algo_info)

        # 为数据库中的节点补充参数 Schema（按类型查注册表）
        for node in nodes:
            if 'parameters_schema' not in node:
                node['parameters_schema'] = get_parameters_schema(
                    node.get('type'), ALGORITHMS.get(node.get('type'))
                )

        # 如果没有节点数据，返回默认节点
        if not nodes:
            # ... 原有的默认节点代码 ...
            pass

        return jsonify({
            'status': 'success',
            'nodes': nodes
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取节点列表失败: {str(e)}'
        })


@app.route('/api/nodes/<node_type>/schema', methods=['GET'])
def get_node_schema(node_type):
    """获取指定节点类型的参数 Schema（供前端渲染参数配置面板）"""
    try:
        schema = get_parameters_schema(node_type, ALGORITHMS.get(node_type))
        return jsonify({
            'status': 'success',
            'node_type': node_type,
            'parameters_schema': schema
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取节点参数Schema失败: {str(e)}'
        })



@app.route('/api/nodes/create', methods=['POST'])
def create_node():
    """创建新节点"""
    try:
        data = request.get_json()

        # 验证必要字段
        required_fields = ['node_id', 'name', 'type', 'description']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'status': 'error',
                    'message': f'字段 {field} 不能为空'
                })

        # 处理文件上传（如果有）
        if 'script_file' in request.files:
            file = request.files['script_file']
            if file and file.filename.endswith('.py'):
                # 保存文件到 algorithms 目录
                algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
                os.makedirs(algorithms_dir, exist_ok=True)

                file_path = os.path.join(algorithms_dir, file.filename)
                file.save(file_path)
                data['script_file'] = file.filename

        # 验证算法文件语法
        if data.get('script_file'):
            validation_result = validate_python_file(data['script_file'])
            if not validation_result['valid']:
                return jsonify({
                    'status': 'error',
                    'message': f'Python文件语法错误: {validation_result["error"]}'
                })
        # 保存节点到数据库
        result = satellite_db.save_node_algorithm(data)

        if result:
            return jsonify({
                'status': 'success',
                'message': '节点创建成功',
                'node': data
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '节点创建失败'
            })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'创建节点失败: {str(e)}'
        })


@app.route('/api/nodes/update/<node_id>', methods=['POST'])
def update_node(node_id):
    """更新节点"""
    try:
        data = request.get_json()

        # 检查节点是否存在
        existing_node = satellite_db.get_node_algorithm(node_id)
        if not existing_node:
            return jsonify({
                'status': 'error',
                'message': f'节点 {node_id} 不存在'
            })

        # 处理文件更新（如果有）
        if 'script_file' in request.files:
            file = request.files['script_file']
            if file and file.filename.endswith('.py'):
                algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
                file_path = os.path.join(algorithms_dir, file.filename)
                file.save(file_path)
                data['script_file'] = file.filename

        # 验证算法文件语法
        if data.get('script_file'):
            validation_result = validate_python_file(data['script_file'])
            if not validation_result['valid']:
                return jsonify({
                    'status': 'error',
                    'message': f'Python文件语法错误: {validation_result["error"]}'
                })
        # 更新节点数据
        data['node_id'] = node_id  # 确保node_id不变
        result = satellite_db.save_node_algorithm(data)

        if result:
            return jsonify({
                'status': 'success',
                'message': '节点更新成功',
                'node': data
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '节点更新失败'
            })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'更新节点失败: {str(e)}'
        })


@app.route('/api/nodes/delete/<node_id>', methods=['DELETE'])
def delete_node(node_id):
    """删除节点"""
    try:
        # 检查节点是否存在
        existing_node = satellite_db.get_node_algorithm(node_id)
        if not existing_node:
            return jsonify({
                'status': 'error',
                'message': f'节点 {node_id} 不存在'
            })

        # 删除节点算法文件（可选）
        if existing_node.get('script_file'):
            try:
                algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
                file_path = os.path.join(algorithms_dir, existing_node['script_file'])
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                print(f"删除算法文件失败: {e}")

        # 从数据库删除节点
        result = satellite_db.delete_node_algorithm(node_id)

        if result:
            return jsonify({
                'status': 'success',
                'message': '节点删除成功'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '节点删除失败'
            })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'删除节点失败: {str(e)}'
        })

@app.route('/api/nodes/debug', methods=['POST'])
def debug_node():
    """调试节点算法"""
    try:
        data = request.get_json()
        node_id = data.get('node_id')
        satellite_id = data.get('satellite_id')
        test_parameters = data.get('parameters', {})

        if not node_id:
            return jsonify({
                'status': 'error',
                'message': '节点ID不能为空'
            })

        # 获取节点信息
        node_info = satellite_db.get_node_algorithm(node_id)
        if not node_info:
            return jsonify({
                'status': 'error',
                'message': f'节点 {node_id} 不存在'
            })

        # 获取卫星数据
        satellite_data = None
        if satellite_id:
            csv_data = satellite_db.get_satellite_csv_data(satellite_id)
            if csv_data:
                satellite_data = {
                    'satellite_id': satellite_id,
                    'csv_data': csv_data,
                    'satellite_info': satellite_db.get_satellite_by_id(satellite_id)
                }
        # 执行算法调试
        debug_result = execute_node_debug(node_info, satellite_data, test_parameters)

        # 保存调试结果到数据库
        debug_data = {
            'node_id': node_id,
            'node_name': node_info.get('name'),
            'satellite_id': satellite_id,
            'input_parameters': test_parameters,
            'output_result': debug_result,
            'execution_time': datetime.datetime.now().isoformat(),
            'status': 'success' if debug_result.get('success') else 'error'
        }

        satellite_db.save_node_debug_result(debug_data)

        return jsonify({
            'status': 'success',
            'output': debug_result.get('output', ''),
            'logs': debug_result.get('logs', []),
            'result': debug_result.get('result'),
            'execution_time': debug_result.get('execution_time')
        })
    except Exception as e:
        # 保存错误结果
        debug_data = {
            'node_id': data.get('node_id'),
            'satellite_id': data.get('satellite_id'),
            'input_parameters': data.get('parameters', {}),
            'output_result': {'error': str(e)},
            'execution_time': datetime.datetime.now().isoformat(),
            'status': 'error'
        }
        satellite_db.save_node_debug_result(debug_data)

        return jsonify({
            'status': 'error',
            'message': f'节点调试失败: {str(e)}',
            'output': '',
            'logs': [f'错误: {str(e)}']
        })


# 辅助函数
def validate_python_file(filename):
    """验证Python文件语法"""
    try:
        algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
        file_path = os.path.join(algorithms_dir, filename)

        # 使用subprocess检查语法
        result = subprocess.run(
            [sys.executable, '-m', 'py_compile', file_path],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            return {'valid': True}
        else:
            return {
                'valid': False,
                'error': result.stderr
            }

    except subprocess.TimeoutExpired:
        return {
            'valid': False,
            'error': '语法检查超时'
        }
    except Exception as e:
        return {
            'valid': False,
            'error': str(e)
        }


def execute_node_debug(node_info, satellite_data, parameters):
    """执行节点调试"""
    try:
        start_time = datetime.datetime.now()

        # 根据节点类型选择执行方式
        node_type = node_info.get('type')
        script_file = node_info.get('script_file')

        # 如果节点类型在ALGORITHMS映射中，使用现有的算法类
        if node_type in ALGORITHMS:
            algorithm_class = ALGORITHMS[node_type]
            algorithm_instance = algorithm_class()

            # 准备输入数据
            input_data = {
                'satellite_data': satellite_data,
                'parameters': parameters
            }

            # 执行算法
            result = algorithm_instance.execute(input_data)

            execution_time = (datetime.datetime.now() - start_time).total_seconds()

            return {
                'success': True,
                'output': '算法执行成功',
                'logs': [
                    f'开始执行 {node_info.get("name")}',
                    f'使用卫星数据: {satellite_data is not None}',
                    f'参数: {parameters}',
                    f'执行时间: {execution_time:.2f}秒'
                ],
                'result': result,
                'execution_time': execution_time
            }

        # 如果使用自定义脚本文件
        elif script_file:
            return execute_custom_script(script_file, satellite_data, parameters)

        else:
            return {
                'success': False,
                'output': '不支持的节点类型',
                'logs': [f'错误: 节点类型 {node_type} 不支持'],
                'execution_time': 0
            }

    except Exception as e:
        execution_time = (datetime.datetime.now() - start_time).total_seconds()
        return {
            'success': False,
            'output': f'算法执行失败: {str(e)}',
            'logs': [f'错误: {str(e)}'],
            'execution_time': execution_time
        }


def execute_custom_script(script_file, satellite_data, parameters):
    """执行自定义Python脚本"""
    try:
        # 动态导入脚本
        algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
        script_path = os.path.join(algorithms_dir, script_file)

        # 创建临时模块
        spec = importlib.util.spec_from_file_location("custom_algorithm", script_path)
        module = importlib.util.module_from_spec(spec)

        # 执行模块
        spec.loader.exec_module(module)

        # 调用主要的执行函数
        if hasattr(module, 'execute'):
            result = module.execute(satellite_data, parameters)
            return {
                'success': True,
                'output': '自定义脚本执行成功',
                'logs': ['自定义脚本加载成功', 'execute函数调用成功'],
                'result': result
            }
        else:
            return {
                'success': False,
                'output': '脚本中没有找到execute函数',
                'logs': ['错误: 脚本中没有execute函数']
            }

    except Exception as e:
        return {
            'success': False,
            'output': f'自定义脚本执行失败: {str(e)}',
            'logs': [f'错误: {str(e)}']
        }


# 添加调试历史查询接口
@app.route('/api/nodes/debug/history', methods=['GET'])
def get_node_debug_history():
    """获取节点调试历史"""
    try:
        node_id = request.args.get('node_id')
        limit = int(request.args.get('limit', 10))

        debug_history = satellite_db.get_node_debug_history(node_id, limit)

        return jsonify({
            'status': 'success',
            'debug_history': debug_history
        })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取调试历史失败: {str(e)}'
        })

# 节点管理数据库启动函数
def initialize_node_data():
    """初始化节点数据"""
    try:
        # 检查数据库中是否有节点数据
        existing_nodes = satellite_db.get_all_node_algorithms()

        if not existing_nodes:
            print("初始化默认节点数据...")
            # 节点数据会在 list_nodes 接口中自动创建
        else:
            print(f"已加载 {len(existing_nodes)} 个节点算法")

    except Exception as e:
        print(f"初始化节点数据失败: {e}")

# 工作流历史目录
HISTORY_DIR = os.path.join(os.path.dirname(__file__), 'history')

# 确保历史目录存在
os.makedirs(HISTORY_DIR, exist_ok=True)


@app.route('/api/workflow/export', methods=['POST'])
def export_workflow():
    """导出工作流到history目录"""
    try:
        data = request.json
        workflow_data = data.get('workflow_data')
        filename = data.get('filename', 'workflow')

        if not workflow_data:
            return jsonify({'status': 'error', 'message': '没有工作流数据'})

        # 生成文件名
        timestamp = int(time.time())
        safe_filename = f"{filename}_{timestamp}.json"
        file_path = os.path.join(HISTORY_DIR, safe_filename)

        # 保存工作流数据
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(workflow_data, f, ensure_ascii=False, indent=2)

        return jsonify({
            'status': 'success',
            'message': '工作流导出成功',
            'file_path': file_path,
            'filename': safe_filename
        })

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'导出失败: {str(e)}'})


@app.route('/api/workflow/history', methods=['GET'])
def get_workflow_history():
    """获取历史工作流列表"""
    try:
        workflows = []

        for filename in os.listdir(HISTORY_DIR):
            if filename.endswith('.json'):
                file_path = os.path.join(HISTORY_DIR, filename)
                file_stat = os.stat(file_path)

                workflows.append({
                    'filename': filename,
                    'size': file_stat.st_size,
                    'modified_time': file_stat.st_mtime
                })

        # 按修改时间倒序排列
        workflows.sort(key=lambda x: x['modified_time'], reverse=True)

        return jsonify({
            'status': 'success',
            'workflows': workflows
        })

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'获取历史工作流失败: {str(e)}'})


@app.route('/api/workflow/history/<filename>', methods=['GET'])
def get_workflow_file(filename):
    """获取特定工作流文件内容"""
    try:
        # 安全检查，防止路径遍历
        if '..' in filename or '/' in filename or '\\' in filename:
            return jsonify({'status': 'error', 'message': '无效的文件名'})

        file_path = os.path.join(HISTORY_DIR, filename)

        if not os.path.exists(file_path):
            return jsonify({'status': 'error', 'message': '文件不存在'})

        with open(file_path, 'r', encoding='utf-8') as f:
            workflow_data = json.load(f)

        return jsonify({
            'status': 'success',
            'workflow': workflow_data,
            'filename': filename
        })

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'读取工作流文件失败: {str(e)}'})


@app.route('/api/workflow/history/<filename>', methods=['DELETE'])
def delete_workflow_file(filename):
    """删除工作流文件"""
    try:
        # 安全检查，防止路径遍历
        if '..' in filename or '/' in filename or '\\' in filename:
            return jsonify({'status': 'error', 'message': '无效的文件名'})

        file_path = os.path.join(HISTORY_DIR, filename)

        if not os.path.exists(file_path):
            return jsonify({'status': 'error', 'message': '文件不存在'})

        os.remove(file_path)

        return jsonify({
            'status': 'success',
            'message': '工作流文件已删除'
        })

    except Exception as e:
        return jsonify({'status': 'error', 'message': f'删除工作流文件失败: {str(e)}'})


# 算法节点管理器相关
@app.route('/api/algorithms/scan', methods=['GET'])
def scan_algorithms():
    """扫描algorithms目录下的所有算法文件"""
    algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
    algorithm_files = []
    
    for filename in os.listdir(algorithms_dir):
        if filename.endswith('.py') and not filename.startswith('__'):
            file_path = os.path.join(algorithms_dir, filename)
            
            # 尝试解析算法文件信息
            algorithm_info = extract_algorithm_info(file_path, filename)
            if algorithm_info:
                algorithm_files.append(algorithm_info)
    
    return jsonify({
        'status': 'success',
        'algorithms': algorithm_files,
        'total': len(algorithm_files)
    })

def extract_algorithm_info(file_path, filename):
    """提取算法文件信息"""
    try:
        # 动态导入模块
        module_name = filename[:-3]  # 去掉.py
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        module = importlib.util.module_from_spec(spec)
        
        # 不执行模块，只检查其属性
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        info = {
            'filename': filename,
            'module_name': module_name,
            'path': file_path,
            'size': os.path.getsize(file_path)
        }
        
        # 从文件内容中提取基本信息
        lines = content.split('\n')
        class_name = None
        description = ''
        
        for i, line in enumerate(lines):
            # 查找类定义
            if line.strip().startswith('class ') and ':' in line:
                class_name = line.strip().split('class ')[1].split('(')[0].strip()
                info['class_name'] = class_name
            
            # 查找文档字符串
            if '"""' in line or "'''" in line:
                # 简单提取第一行文档字符串
                start = line.find('"""') + 3 if '"""' in line else line.find("'''") + 3
                if start > 3:  # 找到了文档字符串开始
                    desc_line = line[start:].strip()
                    if desc_line:
                        description = desc_line
                        break
        
        info['description'] = description or f"{filename} 算法"
        
        # 检查是否有execute方法
        if 'def execute' in content:
            info['has_execute_method'] = True
        else:
            info['has_execute_method'] = False
        
        return info
    except Exception as e:
        print(f"解析算法文件 {filename} 失败: {e}")
        return None

@app.route('/api/algorithms/import', methods=['POST'])
def import_algorithm():
    """将算法文件导入为节点类型"""
    data = request.get_json()
    filename = data.get('filename')
    node_type = data.get('node_type')  # 用户指定的节点类型ID
    
    if not filename or not node_type:
        return jsonify({'status': 'error', 'message': '参数不完整'})
    
    algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
    file_path = os.path.join(algorithms_dir, filename)
    
    if not os.path.exists(file_path):
        return jsonify({'status': 'error', 'message': '算法文件不存在'})
    
    try:
        # 提取算法信息
        algorithm_info = extract_algorithm_info(file_path, filename)
        if not algorithm_info:
            return jsonify({'status': 'error', 'message': '无法解析算法文件'})
        
        # 创建节点类型记录
        node_data = {
            'node_id': node_type,
            'name': algorithm_info.get('class_name', filename[:-3]),
            'type': node_type,
            'description': algorithm_info.get('description', ''),
            'dependencies': 'pandas\nnumpy',  # 可以进一步分析依赖
            'parameters': [],  # 可以进一步分析参数
            'script_file': filename,
            'status': 'active'
        }
        
        # 保存到数据库
        result = satellite_db.save_node_algorithm(node_data)
        
        if result:
            # 更新ALGORITHMS映射（动态添加）
            module_name = filename[:-3]
            module_path = f"algorithms.{module_name}"
            
            try:
                # 动态导入算法类
                module = __import__(module_path, fromlist=[algorithm_info.get('class_name', '')])
                algorithm_class = getattr(module, algorithm_info.get('class_name', ''), None)
                
                if algorithm_class:
                    # 添加到ALGORITHMS映射中
                    ALGORITHMS[node_type] = algorithm_class
                    print(f"算法 {node_type} 已动态添加到ALGORITHMS映射")
            except Exception as e:
                print(f"动态导入算法类失败，但节点已保存: {e}")
            
            return jsonify({
                'status': 'success',
                'message': '算法导入成功',
                'node': node_data
            })
        else:
            return jsonify({'status': 'error', 'message': '保存节点失败'})
            
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'导入算法失败: {str(e)}'})


# ============== AI 生成 / 适配算法节点（skills）==============

def _extract_skill_class_name(source):
    """从源码中找出算法类名：优先继承 BaseSkill 的类，否则取第一个带 execute 的类。"""
    import ast as _ast
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return None
    fallback = None
    for node in _ast.walk(tree):
        if isinstance(node, _ast.ClassDef):
            for base in node.bases:
                if (isinstance(base, _ast.Name) and base.id == 'BaseSkill') or \
                   (isinstance(base, _ast.Attribute) and base.attr == 'BaseSkill'):
                    return node.name
            methods = [n.name for n in node.body if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))]
            if 'execute' in methods and fallback is None:
                fallback = node.name
    return fallback


@app.route('/api/skills/generate', methods=['POST'])
def skill_generate():
    """AI 根据自然语言需求生成算法节点源码（仅预览，不落盘）。"""
    data = request.get_json() or {}
    description = data.get('description', '').strip()
    if not description:
        return jsonify({'status': 'error', 'message': '请描述要生成的算法节点'}), 400
    result = ai_assistant.generate_skill(description)
    if result['status'] != 'success':
        return jsonify({'status': 'error', 'message': result['error'], 'source': result.get('source', '')})
    source = result['source']
    class_name = _extract_skill_class_name(source)
    return jsonify({
        'status': 'success',
        'source': source,
        'class_name': class_name,
        'node_type': (class_name or '').lower(),
    })


@app.route('/api/skills/adapt', methods=['POST'])
def skill_adapt():
    """把用户上传的 .py 源码自适应包装成符合 BaseSkill 契约（反射优先，AI 兜底；仅预览）。"""
    from app_utils import skill_adapter
    data = request.get_json() or {}
    source = data.get('source', '')
    if not source.strip():
        return jsonify({'status': 'error', 'message': '请提供算法代码'}), 400
    # 反射优先，AI 兜底
    result = skill_adapter.adapt(source, ai_fn=ai_assistant.adapt_skill_with_ai)
    if result['status'] == 'ok':
        class_name = result['class_name'] or _extract_skill_class_name(result['wrapped_source'])
        return jsonify({
            'status': 'success',
            'method': result['method'],
            'source': result['wrapped_source'],
            'class_name': class_name,
            'node_type': (class_name or '').lower(),
            'report': result['report'],
        })
    # need_manual
    return jsonify({
        'status': 'need_manual',
        'message': '无法自动适配，请手动调整代码',
        'report': result.get('report', []),
        'missing': result.get('missing', []),
    })


@app.route('/api/skills/commit', methods=['POST'])
def skill_commit():
    """把（已预览确认的）算法源码安全校验后落盘 algorithms/ 并热注册。"""
    from app_utils import skill_safety
    data = request.get_json() or {}
    source = data.get('source', '')
    node_type = (data.get('node_type') or '').strip().lower()

    if not source.strip():
        return jsonify({'status': 'error', 'message': '源码为空'}), 400

    # 确定类名与文件名
    class_name = _extract_skill_class_name(source)
    if not class_name:
        return jsonify({'status': 'error', 'message': '源码中未找到合法的算法类（需继承 BaseSkill 或含 execute）'}), 400
    if not node_type:
        node_type = class_name.lower()
    # 文件名 = 类名转 snake_case
    import re as _re
    filename = _re.sub(r'(?<!^)(?=[A-Z])', '_', class_name).lower()
    filename = _re.sub(r'[^a-z0-9_]', '_', filename) + '.py'

    # 安全校验（源码 + 文件名）
    safety = skill_safety.check(source, filename)
    if not safety['safe']:
        return jsonify({'status': 'error', 'message': '安全校验未通过，已拒绝写入',
                        'violations': safety['violations']}), 400

    algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
    file_path = os.path.join(algorithms_dir, filename)
    if os.path.exists(file_path):
        return jsonify({'status': 'error', 'message': f'同名算法文件已存在: {filename}'}), 400

    try:
        # 写盘
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(source)

        # 热注册：import + 反射取算法类 → ALGORITHMS
        module_path = f"algorithms.{filename[:-3]}"
        module = __import__(module_path, fromlist=[class_name])
        algorithm_class = getattr(module, class_name, None)
        if not algorithm_class:
            os.remove(file_path)
            return jsonify({'status': 'error', 'message': f'导入后未找到类 {class_name}'}), 500
        ALGORITHMS[node_type] = algorithm_class

        # 写库记录
        node_data = {
            'node_id': node_type,
            'name': getattr(algorithm_class, 'NAME', '') or class_name,
            'type': node_type,
            'description': getattr(algorithm_class, 'DESCRIPTION', '') or (algorithm_class.__doc__ or '').strip(),
            'dependencies': 'pandas\nnumpy',
            'parameters': getattr(algorithm_class, 'PARAMETERS_SCHEMA', []),
            'script_file': filename,
            'status': 'active'
        }
        satellite_db.save_node_algorithm(node_data)

        return jsonify({'status': 'success', 'message': '算法节点已创建并注册',
                        'node_type': node_type, 'class_name': class_name,
                        'filename': filename, 'node': node_data})
    except Exception as e:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        return jsonify({'status': 'error', 'message': f'落盘/注册失败: {str(e)}'}), 500


def load_algorithms_dynamically():
    """动态加载algorithms目录下的算法"""
    algorithms_dir = os.path.join(os.path.dirname(__file__), 'algorithms')
    print("\n" + "="*50)
    print("🔄 开始动态加载算法...")
    
    loaded_count = 0
    skipped_classes = {'ReportGenerator','DataExtractor','BaseSkill'}  # 要跳过的基类
    
    # 创建一个局部的算法映射
    dynamic_algorithms = {}
    
    for filename in os.listdir(algorithms_dir):
        if filename.endswith('.py') and not filename.startswith('__'):
            module_name = filename[:-3]
            module_path = f"algorithms.{module_name}"
            
            try:
                module = __import__(module_path, fromlist=['*'])
                
                # 查找模块中的类
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if inspect.isclass(attr) and hasattr(attr, 'execute'):
                        # 跳过基类
                        if attr_name in skipped_classes:
                            print(f"⏭️  跳过基类: {attr_name}")
                            continue
                        
                        # 为每个类生成唯一的算法类型键
                        # 使用类名转换为小写并用连字符连接
                        algorithm_type = attr_name.lower().replace('_', '-')
                        
                        # 如果类有指定的类型属性，使用它
                        if hasattr(attr, 'algorithm_type'):
                            algorithm_type = getattr(attr, 'algorithm_type')
                        
                        # 避免重复键
                        if algorithm_type in dynamic_algorithms:
                            # 如果已经存在，添加后缀
                            original_type = algorithm_type
                            suffix = 1
                            while algorithm_type in dynamic_algorithms:
                                algorithm_type = f"{original_type}-{suffix}"
                                suffix += 1
                            print(f"⚠️  算法类型 {original_type} 已存在，使用 {algorithm_type}")
                        
                        # 注册算法
                        dynamic_algorithms[algorithm_type] = attr
                        loaded_count += 1
                        print(f"✅ 加载算法: {algorithm_type} -> {attr_name} ({filename})")
                        
            except Exception as e:
                print(f"❌ 加载算法 {filename} 失败: {e}")
    
    print(f"📊 共加载 {loaded_count} 个算法")
    print("="*50 + "\n")
    
    # 返回动态加载的算法映射
    return dynamic_algorithms



@app.route('/api/debug/datafiles', methods=['GET'])
def debug_datafiles():
    """调试接口：获取所有数据文件信息"""
    try:
        # 获取所有数据文件
        all_files = []
        for satellite in satellite_db.get_all_satellites():
            files = satellite_db.get_satellite_data_files(satellite['satellite_id'])
            for f in files:
                all_files.append({
                    'satellite_id': satellite['satellite_id'],
                    'satellite_name': satellite['name'],
                    'data_type': f['data_type'],
                    'filename': f['filename'],
                    'created_at': f.get('created_at')
                })
        return jsonify({
            'status': 'success',
            'data_files': all_files
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/jiemian3')
def jiemian3():
    """增量优化式故障检测系统界面"""
    from flask import redirect
    return redirect('http://localhost:5002')



@app.route('/api/reports/<filename>')
def download_report(filename):
    """下载生成的报告文件"""
    try:
        # 安全地构建文件路径
        safe_filename = os.path.basename(filename)
        reports_dir = os.path.join(os.getcwd(), 'reports')
        filepath = os.path.join(reports_dir, safe_filename)
        
        # 检查文件是否存在
        if not os.path.exists(filepath):
            return jsonify({
                'status': 'error',
                'message': f'报告文件不存在: {safe_filename}'
            }), 404
        
        # 检查路径是否在reports目录内（防止目录遍历攻击）
        if not os.path.commonpath([filepath, reports_dir]) == reports_dir:
            return jsonify({
                'status': 'error',
                'message': '非法文件路径'
            }), 403
        
        # 发送文件
        return send_file(
            filepath,
            as_attachment=True,
            download_name=safe_filename,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'文件下载失败: {str(e)}'
        }), 500

@app.route('/api/satellite/<satellite_id>/datafiles', methods=['GET'])
def get_satellite_data_files(satellite_id):
    """获取卫星的数据文件列表"""
    try:
        data_files = satellite_db.get_satellite_data_files(satellite_id)
        return jsonify({
            'status': 'success',
            'data_files': data_files
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取数据文件失败: {str(e)}'
        })

@app.route('/api/satellite/<satellite_id>/datafiles/upload', methods=['POST'])
def upload_satellite_data_file(satellite_id):
    """上传卫星数据文件"""
    try:
        # 检查卫星是否存在
        satellite = satellite_db.get_satellite_by_id(satellite_id)
        if not satellite:
            return jsonify({
                'status': 'error',
                'message': '卫星不存在'
            })
        
        data = request.get_json()
        file_data = data.get('file_data')
        data_type = data.get('data_type')
        filename = data.get('filename')
        
        if not all([file_data, data_type, filename]):
            return jsonify({
                'status': 'error',
                'message': '缺少必要参数'
            })
        
        # 保存数据文件
        result = satellite_db.save_satellite_data_file(
            satellite_id, file_data, data_type, filename
        )
        
        if result:
            return jsonify({
                'status': 'success',
                'message': '数据文件上传成功'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '数据文件上传失败'
            })
            
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'上传数据文件失败: {str(e)}'
        })

@app.route('/api/satellite/<satellite_id>/datafiles/<data_type>', methods=['DELETE'])
def delete_satellite_data_file(satellite_id, data_type):
    """删除卫星数据文件"""
    try:
        result = satellite_db.delete_satellite_data_file(satellite_id, data_type)
        
        if result:
            return jsonify({
                'status': 'success',
                'message': '数据文件删除成功'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '数据文件删除失败或不存在'
            })
            
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'删除数据文件失败: {str(e)}'
        })


@app.route('/api/knowledge-base/info', methods=['POST'])
def get_knowledge_base_info():
    """获取知识库信息接口"""
    try:
        data = request.get_json()
        query_type = data.get('query_type', 'all')
        
        # 调用AI助手的方法获取知识库信息
        knowledge_info = ai_assistant.get_knowledge_base_info(query_type)
        
        return jsonify({
            'status': 'success',
            'knowledge_info': knowledge_info
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取知识库信息失败: {str(e)}'
        })
def process_dynamic_algorithms(algorithms_dict):
    """处理动态加载的算法字典，转换为带有详细信息的格式"""
    try:
        # 构建算法信息字典
        algorithms_info = {}
        for algo_type, algo_class in algorithms_dict.items():
            # 获取类的基本信息
            class_name = algo_class.__name__

            # —— 优先读 BaseSkill 风格的自描述类属性，读不到再回退类名启发式 ——
            attr_name = getattr(algo_class, 'NAME', '') or ''
            attr_desc = getattr(algo_class, 'DESCRIPTION', '') or ''
            attr_category = getattr(algo_class, 'CATEGORY', '') or ''

            # 描述：类属性 > docstring > 兜底
            description = attr_desc or getattr(algo_class, '__doc__', '') or f'算法: {class_name}'
            description = description.strip() if isinstance(description, str) else f'算法: {class_name}'

            # 分类：类属性优先，否则按类名子串猜
            if attr_category:
                category = attr_category
            else:
                category = '数据分析'
                if 'Analysis' in class_name or 'Analyzer' in class_name:
                    category = '分析算法'
                elif 'Report' in class_name:
                    category = '报告生成'
                elif 'Data' in class_name or 'Collector' in class_name:
                    category = '数据采集'
                elif 'Standardization' in class_name or 'Processing' in class_name:
                    category = '数据处理'
                elif 'Detection' in class_name or 'Anomaly' in class_name:
                    category = '异常检测'
                elif 'Evaluation' in class_name or 'Performance' in class_name:
                    category = '性能评估'
                elif 'Trend' in class_name:
                    category = '趋势分析'
                elif 'Correlation' in class_name:
                    category = '相关性分析'

            # 存储算法信息（name 优先用中文显示名）
            algorithms_info[algo_type] = {
                'name': attr_name or class_name,
                'description': description,
                'category': category
            }

        return algorithms_info
        
    except Exception as e:
        print(f"处理动态算法信息失败: {e}")
        # 返回一个默认的算法信息字典
        return {
            'data-analysis': {
                'name': 'DataCollectionAgent',
                'description': '数据采集算法',
                'category': '数据采集'
            },
            'data-standardization': {
                'name': 'DataStandardization',
                'description': '数据标准化算法',
                'category': '数据处理'
            }
        }



@app.route('/api/knowledge-base/import-workflow', methods=['POST'])
def import_workflow_to_knowledge_base():
    """导入历史工作流到知识库"""
    try:
        data = request.get_json()
        filename = data.get('filename')
        workflow_data = data.get('workflow_data')
        
        if not filename and not workflow_data:
            return jsonify({
                'status': 'error',
                'message': '请提供文件名或工作流数据'
            })
        
        # 如果提供了文件名，从history目录加载
        if filename:
            # 安全检查，防止路径遍历
            if '..' in filename or '/' in filename or '\\' in filename:
                return jsonify({
                    'status': 'error',
                    'message': '无效的文件名'
                })
            
            history_dir = os.path.join(os.path.dirname(__file__), 'history')
            filepath = os.path.join(history_dir, filename)
            
            if not os.path.exists(filepath):
                return jsonify({
                    'status': 'error',
                    'message': f'文件不存在: {filename}'
                })
            
            with open(filepath, 'r', encoding='utf-8') as f:
                workflow_data = json.load(f)
        
        
        # 转换为知识库格式
        knowledge_entry = WorkflowAdapter.convert_to_knowledge_format(
            workflow_data,
            title=data.get('title', f"导入的工作流: {workflow_data.get('name', '未命名')}"),
            description=data.get('description', f"从历史工作流导入"),
            satellite_types=data.get('satellite_types'),
            analysis_types=data.get('analysis_types'),
            tags=data.get('tags'),
            success_rate=float(data.get('success_rate', 0.85))
        )

        # 添加原始工作流数据，以便以后加载
        knowledge_entry['original_workflow_data'] = workflow_data

        # 初始化知识库并插入数据
        kb = MongoDBKnowledgeBase()
        if not kb.client:
            return jsonify({
                'status': 'error',
                'message': '无法连接到MongoDB知识库'
            })
        
        # 检查是否已存在相同标题的工作流
        existing = kb.workflow_knowledge.find_one({"title": knowledge_entry["title"]})
        if existing:
            return jsonify({
                'status': 'error',
                'message': f'工作流 "{knowledge_entry["title"]}" 已存在于知识库中'
            })
        
        # 插入到知识库
        result = kb.workflow_knowledge.insert_one(knowledge_entry)
        
        return jsonify({
            'status': 'success',
            'message': '工作流已成功导入知识库',
            'knowledge_id': str(result.inserted_id),
            'workflow_title': knowledge_entry["title"],
            'analysis_types': knowledge_entry["analysis_types"],
            'tags': knowledge_entry["tags"]
        })
        
    except json.JSONDecodeError:
        return jsonify({
            'status': 'error',
            'message': 'JSON格式错误'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'导入工作流失败: {str(e)}'
        })

@app.route('/api/knowledge-base/importable-workflows', methods=['GET'])
def get_importable_workflows():
    """获取可导入的历史工作流列表"""
    try:
        history_dir = os.path.join(os.path.dirname(__file__), 'history')
        workflows = []
        
        for filename in os.listdir(history_dir):
            if filename.endswith('.json'):
                filepath = os.path.join(history_dir, filename)
                file_stat = os.stat(filepath)
                
                # 读取文件基本信息
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        workflow_data = json.load(f)
                    
                    workflows.append({
                        'filename': filename,
                        'name': workflow_data.get('name', '未命名工作流'),
                        'size': file_stat.st_size,
                        'modified_time': file_stat.st_mtime,
                        'node_count': len(workflow_data.get('nodes', [])),
                        'connection_count': len(workflow_data.get('connections', []))
                    })
                except:
                    workflows.append({
                        'filename': filename,
                        'name': '无法解析的工作流',
                        'size': file_stat.st_size,
                        'modified_time': file_stat.st_mtime,
                        'node_count': 0,
                        'connection_count': 0
                    })
        
        # 按修改时间倒序排列
        workflows.sort(key=lambda x: x['modified_time'], reverse=True)
        
        return jsonify({
            'status': 'success',
            'workflows': workflows
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取可导入工作流列表失败: {str(e)}'
        })

@app.route('/api/knowledge-base/list', methods=['GET'])
def get_knowledge_base_list():
    """获取知识库列表"""
    try:
        kb = MongoDBKnowledgeBase()
        if not kb.client:
            return jsonify({
                'status': 'error',
                'message': '无法连接到MongoDB知识库'
            })
        
        # 获取所有知识库条目，按创建时间倒序排列
        workflows = list(kb.workflow_knowledge.find().sort('created_time', -1))
        
        # 转换ObjectId为字符串，并移除不需要的字段
        result = []
        for wf in workflows:
            wf['_id'] = str(wf['_id'])
            # 移除原始工作流数据，减少传输量
            wf.pop('original_workflow_data', None)
            result.append(wf)
        
        return jsonify({
            'status': 'success',
            'workflows': result
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取知识库列表失败: {str(e)}'
        })

@app.route('/api/knowledge-base/details/<workflow_id>', methods=['GET'])
def get_knowledge_base_details(workflow_id):
    """获取知识库条目详情"""
    try:
        kb = MongoDBKnowledgeBase()
        if not kb.client:
            return jsonify({
                'status': 'error',
                'message': '无法连接到MongoDB知识库'
            })
        
        # 验证ObjectId格式
        if not ObjectId.is_valid(workflow_id):
            return jsonify({
                'status': 'error',
                'message': '无效的知识库ID格式'
            })
        
        workflow = kb.workflow_knowledge.find_one({'_id': ObjectId(workflow_id)})
        if not workflow:
            return jsonify({
                'status': 'error',
                'message': '知识库条目不存在'
            })
        
        # 转换ObjectId为字符串
        workflow['_id'] = str(workflow['_id'])
        
        return jsonify({
            'status': 'success',
            'workflow': workflow
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'获取知识库详情失败: {str(e)}'
        })

@app.route('/api/knowledge-base/delete/<workflow_id>', methods=['DELETE'])
def delete_knowledge_base_item(workflow_id):
    """删除知识库条目"""
    try:
        kb = MongoDBKnowledgeBase()
        if not kb.client:
            return jsonify({
                'status': 'error',
                'message': '无法连接到MongoDB知识库'
            })
        
        # 验证ObjectId格式
        if not ObjectId.is_valid(workflow_id):
            return jsonify({
                'status': 'error',
                'message': '无效的知识库ID格式'
            })
        
        result = kb.workflow_knowledge.delete_one({'_id': ObjectId(workflow_id)})
        if result.deleted_count == 0:
            return jsonify({
                'status': 'error',
                'message': '知识库条目不存在'
            })
        
        return jsonify({
            'status': 'success',
            'message': '知识库条目已删除'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'删除知识库条目失败: {str(e)}'
        })

@app.route('/api/knowledge-base/load/<workflow_id>', methods=['GET'])
def load_knowledge_base_workflow(workflow_id):
    """加载知识库工作流数据"""
    try:
        kb = MongoDBKnowledgeBase()
        if not kb.client:
            return jsonify({
                'status': 'error',
                'message': '无法连接到MongoDB知识库'
            })
        
        # 验证ObjectId格式
        if not ObjectId.is_valid(workflow_id):
            return jsonify({
                'status': 'error',
                'message': '无效的知识库ID格式'
            })
        
        workflow = kb.workflow_knowledge.find_one({'_id': ObjectId(workflow_id)})
        if not workflow:
            return jsonify({
                'status': 'error',
                'message': '知识库条目不存在'
            })
        
        # 检查是否有原始工作流数据
        if 'original_workflow_data' not in workflow:
            return jsonify({
                'status': 'error',
                'message': '该知识库条目没有保存原始工作流数据'
            })
        
        original_data = workflow['original_workflow_data']
        
        return jsonify({
            'status': 'success',
            'workflow_data': original_data,
            'workflow_title': workflow.get('title', '未命名')
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'加载知识库工作流失败: {str(e)}'
        })

@app.route('/config_input')
def config_input():
    """配置参数输入界面"""
    return render_template('config_input.html')


initialize_satellite_data()
initialize_node_data()
dynamic_algorithms = load_algorithms_dynamically()  
# 处理算法信息
processed_algorithms = process_dynamic_algorithms(dynamic_algorithms)
ai_assistant = SatelliteAIAssistant(processed_algorithms)
# 保持原有的ALGORITHMS映射
ALGORITHMS.update(dynamic_algorithms)
def _find_free_port(preferred=None, start=5100, end=6000):
    """选择一个可用端口：
    1) 若指定 preferred（或环境变量 PORT）且空闲，则用它；
    2) 否则在 [start, end] 区间自动挑第一个未被占用的端口。
    """
    import socket

    def _is_free(p):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(('0.0.0.0', p))
                return True
            except OSError:
                return False

    if preferred and _is_free(preferred):
        return preferred
    for p in range(start, end + 1):
        if _is_free(p):
            return p
    raise RuntimeError(f'在 {start}-{end} 区间未找到可用端口')


if __name__ == '__main__':
    env_port = os.getenv('PORT')
    preferred = int(env_port) if env_port else None
    port = _find_free_port(preferred)
    print(f'🚀 服务启动端口: {port}  ->  http://127.0.0.1:{port}')
    # 关闭 reloader：避免开发期热重载清空进程内任务注册表（SSE 任务状态）
    app.run(host='0.0.0.0', debug=True, port=port, threaded=True, use_reloader=False)
