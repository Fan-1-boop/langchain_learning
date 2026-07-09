# -*- coding: utf-8 -*-
"""
基于 LangGraph 的卫星工作流执行引擎

替换原有的自研 WorkflowExecutor。将前端节点编辑器生成的 DAG（nodes + connections）
转换为 LangGraph 的 StateGraph 并执行。

设计要点：
1. 每个工作流节点 → 一个 LangGraph 图节点（节点函数）
2. 节点之间的数据流通过共享状态 SatelliteWorkflowState 传递
3. 并行分支由 LangGraph 原生的 fan-out / fan-in 调度，state 字段用 reducer 合并并发写入
4. 保留原 WorkflowExecutor 的输入解析逻辑（多输入、多卫星展开、报告批量处理）
5. execute() 返回与原 WorkflowExecutor 完全一致的结果结构，作为 app.py 的无缝替换
"""

import datetime
import operator
from typing import Any, Dict, List, Optional, TypedDict, Annotated

from langgraph.graph import StateGraph, START, END


# ==========================================================================
# 状态定义
# ==========================================================================

def _merge_dicts(left: dict, right: dict) -> dict:
    """node_outputs / results 的 reducer：合并并发分支写入的字典"""
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class SatelliteWorkflowState(TypedDict, total=False):
    """LangGraph 工作流共享状态"""
    initial_data: Any                                   # 初始输入（卫星ID列表等）
    parameters: Dict[str, dict]                         # 各节点参数 {node_id: {...}}
    node_outputs: Annotated[Dict[str, Any], _merge_dicts]   # 各节点原始算法输出 {node_id: result}
    results: Annotated[Dict[str, Any], _merge_dicts]    # 各节点包装结果 {node_id: {type, result, execute_status}}
    execution_log: Annotated[List[dict], operator.add]  # 执行日志（时间戳 + 节点 + 状态）


# ==========================================================================
# 执行器
# ==========================================================================

class LangGraphWorkflowExecutor:
    """LangGraph 工作流执行引擎"""

    def __init__(self, algorithms: Dict[str, Any]):
        """
        :param algorithms: 算法类型 -> 算法类 的映射（即 app.py 中的 ALGORITHMS）
        """
        self.algorithms = algorithms

    # ----------------------------------------------------------------------
    # 对外主入口（与原 WorkflowExecutor.execute 签名兼容）
    # ----------------------------------------------------------------------
    def execute(self, data, nodes, connections, parameters: Optional[Dict[str, dict]] = None,
                event_sink=None):
        """
        执行工作流。

        :param data:        初始输入数据（dict，含 satellite_ids 等）
        :param nodes:       节点列表 [{id, type, title, ...}]
        :param connections: 连接列表 [{source:{nodeId}, target:{nodeId}}, ...]
        :param parameters:  各节点参数 {node_id: {param: value}}
        :param event_sink:  可选回调 fn(event: dict)，每个节点完成时推送（供 SSE 使用）
        :return: {node_id: {'type', 'result', 'execute_status'}}  —— 与原执行器一致
        """
        parameters = parameters or {}

        # 构建并编译 LangGraph
        graph = self._build_graph(nodes, connections, parameters, event_sink)

        initial_state: SatelliteWorkflowState = {
            'initial_data': data,
            'parameters': parameters,
            'node_outputs': {},
            'results': {},
            'execution_log': [],
        }

        print(f"\n🔧 LangGraph 工作流执行器启动")
        print(f"   节点数: {len(nodes)}, 连接数: {len(connections)}")

        # 设置递归上限，避免极端环路卡死
        final_state = graph.invoke(initial_state, config={'recursion_limit': max(50, len(nodes) * 4)})

        results = final_state.get('results', {})
        print(f"   ✅ 执行完成，产出 {len(results)} 个节点结果\n")
        return results

    def execute_with_log(self, data, nodes, connections, parameters=None, event_sink=None):
        """与 execute 相同，但额外返回执行日志（results, execution_log）"""
        parameters = parameters or {}
        graph = self._build_graph(nodes, connections, parameters, event_sink)
        initial_state = {
            'initial_data': data, 'parameters': parameters,
            'node_outputs': {}, 'results': {}, 'execution_log': [],
        }
        final_state = graph.invoke(initial_state, config={'recursion_limit': max(50, len(nodes) * 4)})
        return final_state.get('results', {}), final_state.get('execution_log', [])

    # ----------------------------------------------------------------------
    # 图构建
    # ----------------------------------------------------------------------
    def _build_graph(self, nodes, connections, parameters, event_sink):
        """将 DAG 转换为编译后的 LangGraph StateGraph"""
        builder = StateGraph(SatelliteWorkflowState)

        node_ids = [n['id'] for n in nodes]
        node_map = {n['id']: n for n in nodes}

        # 为每个工作流节点注册一个图节点
        for node in nodes:
            node_id = node['id']
            builder.add_node(
                node_id,
                self._make_node_fn(node, connections, node_map, event_sink)
            )

        # 计算入度 / 出度，确定起点和终点
        edges = self._extract_edges(connections, set(node_ids))
        in_degree = {nid: 0 for nid in node_ids}
        out_degree = {nid: 0 for nid in node_ids}
        for src, tgt in edges:
            out_degree[src] += 1
            in_degree[tgt] += 1

        # START → 入度为 0 的节点
        for nid in node_ids:
            if in_degree[nid] == 0:
                builder.add_edge(START, nid)

        # 节点间的边（去重）
        for src, tgt in edges:
            builder.add_edge(src, tgt)

        # 出度为 0 的节点 → END
        for nid in node_ids:
            if out_degree[nid] == 0:
                builder.add_edge(nid, END)

        return builder.compile()

    @staticmethod
    def _extract_edges(connections, valid_ids):
        """从 connections 中提取去重后的 (source_id, target_id) 边集合"""
        edges = set()
        for conn in connections:
            src = LangGraphWorkflowExecutor._extract_node_id(conn.get('source'))
            tgt = LangGraphWorkflowExecutor._extract_node_id(conn.get('target'))
            if src in valid_ids and tgt in valid_ids and src != tgt:
                edges.add((src, tgt))
        return edges

    @staticmethod
    def _extract_node_id(endpoint):
        """从连接端点中提取 nodeId（兼容 dict 和 字符串两种格式）"""
        if isinstance(endpoint, dict) and 'nodeId' in endpoint:
            return endpoint['nodeId']
        return endpoint

    # ----------------------------------------------------------------------
    # 节点函数工厂
    # ----------------------------------------------------------------------
    def _make_node_fn(self, node, connections, node_map, event_sink):
        """为单个工作流节点生成 LangGraph 节点函数（闭包捕获节点上下文）"""
        node_id = node['id']
        node_type = node['type']
        node_title = node.get('title', node_id)

        def node_fn(state: SatelliteWorkflowState) -> dict:
            # 推送"节点开始执行"事件（供 SSE 显示运行中=黄）
            if event_sink:
                try:
                    event_sink({
                        'type': 'node_start',
                        'node_id': node_id,
                        'node_title': node_title,
                        'status': 'running',
                        'timestamp': datetime.datetime.now().isoformat(),
                    })
                except Exception as e:
                    print(f"   ⚠️ node_start 事件推送失败: {e}")

            algorithm_class = self.algorithms.get(node_type)

            # 未知算法类型 → 产出错误结果，保持图结构合法
            if not algorithm_class:
                err = {
                    'status': 'error',
                    'message': f'未知算法类型: {node_type}',
                    'processing_time': datetime.datetime.now().isoformat()
                }
                return self._wrap_output(node_id, node_type, err, event_sink, node_title)

            # 解析输入数据
            node_params = (state.get('parameters') or {}).get(node_id)
            input_data = self._resolve_input(
                node_id, connections, state.get('node_outputs', {}),
                state.get('initial_data'), node_map
            )

            print(f"   🟢 执行节点: {node_title} (类型: {node_type})")

            # 执行算法（含多输入处理）
            try:
                result = self._run_algorithm(algorithm_class, node_type, input_data, node_params)
            except Exception as e:
                import traceback
                print(f"   ❌ 节点执行异常: {node_title} ({node_type}): {str(e)}")
                traceback.print_exc()
                result = {
                    'status': 'error',
                    'message': f'节点执行异常: {str(e)}',
                    'processing_time': datetime.datetime.now().isoformat()
                }

            return self._wrap_output(node_id, node_type, result, event_sink, node_title)

        return node_fn

    def _wrap_output(self, node_id, node_type, result, event_sink, node_title):
        """构建节点状态更新，并推送 SSE 事件"""
        status = result.get('status', 'unknown') if isinstance(result, dict) else 'unknown'
        log_entry = {
            'node_id': node_id,
            'node_type': node_type,
            'node_title': node_title,
            'status': status,
            'timestamp': datetime.datetime.now().isoformat(),
        }

        if event_sink:
            try:
                event_sink({
                    'type': 'node_complete',
                    'node_id': node_id,
                    'node_title': node_title,
                    'status': status,
                    'message': result.get('message', '') if isinstance(result, dict) else '',
                    'timestamp': log_entry['timestamp'],
                })
            except Exception as e:
                print(f"   ⚠️ 事件推送失败: {e}")

        return {
            'node_outputs': {node_id: result},
            'results': {node_id: {
                'type': node_type,
                'result': result,
                'execute_status': status,
            }},
            'execution_log': [log_entry],
        }

    # ----------------------------------------------------------------------
    # 算法执行（移植自原 WorkflowExecutor，含多输入逻辑）
    # ----------------------------------------------------------------------
    def _run_algorithm(self, algorithm_class, node_type, input_data, node_params):
        """执行算法，处理单输入 / 多输入 / 报告批量 三种情形"""
        algorithm = algorithm_class()

        # 单输入模式
        if not isinstance(input_data, list):
            return self._call_execute(algorithm, input_data, node_params)

        # 多输入 - 报告生成类：整批传入，一次执行
        if node_type in ['genericreportgenerator']:
            if input_data and isinstance(input_data[0], dict) and 'status' in input_data[0]:
                report_input = input_data
            else:
                report_input = {'results': input_data}
            return self._call_execute(algorithm, report_input, node_params)

        # 多输入 - 其他算法：逐个执行后汇总
        individual_results = []
        error_messages = []
        for i, single_input in enumerate(input_data):
            try:
                single_result = self._call_execute(algorithm, single_input, node_params)
                individual_results.append(single_result)
                if isinstance(single_result, dict) and single_result.get('status') == 'error':
                    error_messages.append(f"输入{i + 1}错误: {single_result.get('message', '未知错误')}")
            except Exception as e:
                error_messages.append(f"输入{i + 1}执行异常: {str(e)}")
                individual_results.append({
                    'status': 'error',
                    'message': f'输入{i + 1}执行异常: {str(e)}',
                    'processing_time': datetime.datetime.now().isoformat()
                })

        success_count = len([r for r in individual_results
                             if isinstance(r, dict) and r.get('status') == 'success'])
        base = {
            'results': individual_results,
            'input_count': len(input_data),
            'success_count': success_count,
            'processing_time': datetime.datetime.now().isoformat(),
            'metadata': {'processing_mode': 'multi_input', 'algorithm': node_type},
        }
        if not error_messages:
            base.update({'status': 'success', 'message': f'成功处理 {len(input_data)} 个输入'})
        else:
            base.update({
                'status': 'error',
                'message': f'处理失败: {len(error_messages)}/{len(input_data)} 个输入出错',
                'errors': error_messages,
            })
        return base

    @staticmethod
    def _call_execute(algorithm, input_data, node_params):
        """统一调用算法 execute，传入节点参数（若有）"""
        if node_params:
            return algorithm.execute(input_data, node_params)
        return algorithm.execute(input_data)

    # ----------------------------------------------------------------------
    # 输入解析（移植自原 WorkflowExecutor._get_input_data_for_node）
    # ----------------------------------------------------------------------
    def _resolve_input(self, node_id, connections, node_outputs, initial_data, node_map):
        """根据连接关系解析节点输入：无入边用初始数据，多入边返回列表"""
        # 找到所有指向当前节点的源节点
        input_sources = []
        for conn in connections:
            tgt = self._extract_node_id(conn.get('target'))
            if tgt == node_id:
                input_sources.append(self._extract_node_id(conn.get('source')))

        # 无输入连接 → 使用初始数据（数据读取器节点会自行从中提取 satellite_ids）
        if not input_sources:
            return initial_data

        # 收集已执行源节点的输出
        available_inputs = []
        for source_id in input_sources:
            if source_id not in node_outputs:
                continue
            source_output = node_outputs[source_id]

            # 源节点是多输入节点 → 展开其 results 列表
            if (isinstance(source_output, dict)
                    and source_output.get('metadata', {}).get('processing_mode') == 'multi_input'
                    and 'results' in source_output):
                # 展开 multi_input 的每个 result；若某 result 仍是多卫星格式，继续拆包
                for res in source_output['results']:
                    if self._is_multi_satellite_output(res):
                        available_inputs.extend(self._convert_multi_satellite_to_list(res))
                    else:
                        available_inputs.append(res)
            # 源节点是多卫星输出 → 拆分为多个输入
            elif self._is_multi_satellite_output(source_output):
                available_inputs.extend(self._convert_multi_satellite_to_list(source_output))
            else:
                available_inputs.append(source_output)

        if not available_inputs:
            return initial_data
        if len(available_inputs) == 1:
            return available_inputs[0]
        return available_inputs

    @staticmethod
    def _is_multi_satellite_output(node_output):
        """判断节点输出是否为多卫星格式：data 字段是 {卫星ID: {...}} 字典"""
        if not isinstance(node_output, dict) or 'data' not in node_output:
            return False
        data_field = node_output['data']
        if not isinstance(data_field, dict) or not data_field:
            return False
        for value in data_field.values():
            if not isinstance(value, dict):
                return False
            if 'satellite_id' not in value and 'status' not in value:
                return False
        return True

    @staticmethod
    def _convert_multi_satellite_to_list(node_output):
        """将多卫星输出拆分为独立的卫星输入列表"""
        data_field = node_output['data']
        satellite_inputs = []
        for satellite_id, satellite_data in data_field.items():
            satellite_input = dict(satellite_data)
            satellite_input.setdefault('satellite_id', satellite_id)
            if 'metadata' in node_output:
                satellite_input.setdefault('metadata', {})['source_metadata'] = node_output['metadata']
            satellite_inputs.append(satellite_input)
        return satellite_inputs
