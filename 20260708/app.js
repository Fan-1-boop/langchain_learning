const { createApp, ref, reactive, computed, onMounted, onUnmounted,watch } = Vue;




createApp({
    setup() {


        
        // 大模型对话相关数据
        const chatCollapsed = ref(false);
        const chatMessages = ref([
            {
                type: 'assistant',
                content: '📋 **界面操作指南**\n\n1. **选择卫星数据**：在左侧卫星列表中选择要分析的卫星，点击卫星名称查看其数据文件\n2. **创建工作流**：\n   - 从右侧算法库拖拽节点到中间画布\n   - 点击节点右侧的输出端口，再点击目标节点的输入端口创建连接\n   - 按ESC键可取消连接操作\n3. **运行工作流**：\n   - 选择卫星后，点击"运行"按钮执行工作流\n   - 分析结果将显示在报告中\n4. **AI自动生成工作流**：\n   - 在对话框输入"分析"、"诊断"、"评估"等词语\n   - AI会根据您的需求自动生成工作流\n   - 确认无误后点击"运行"按钮执行\n\n💡 **提示**：初始工作流已加载到画布中，您可以直接使用或进行修改。',
                timestamp: new Date()
            }
        ]);

        const userInput = ref('');
        const isAssistantTyping = ref(false);

        // 对话框大小调整相关数据
        const chatPanelHeight = ref(350); // 默认高度，与CSS保持一致
        const isResizing = ref(false);
        const resizeStartY = ref(0);
        const resizeStartHeight = ref(0);
        const chatBody = ref(null); //


        // 卫星数据（从后端动态获取）
        const geoSatellites = ref([]);
        const leoSatellites = ref([]);

        // 在setup()函数中添加
        const selectedDataFiles = ref({}); // 格式: { '卫星ID-数据类型': true }

        // 工作流相关数据
        const workflowName = ref('');
        const nodes = ref([]);
        const connections = ref([]);
        const selectedNode = ref(null);
        const connecting = ref(false);
        const connectionSource = ref(null);
        const selectedSatellites = ref([]);
        const executionStatus = ref(null);
        const executionResult = ref(null);
        const showResults = ref(false);
        // 工作流异步执行 / SSE 相关
        const currentTaskId = ref(null);     // 当前执行任务ID（供节点输出查看使用）
        let workflowEventSource = null;       // SSE 连接句柄（非响应式）
        // 报告生成相关数据
        const showReport = ref(false);
        const reportLoading = ref(false);
        const reportError = ref(null);
        const reportTitle = ref('');
        const reportTime = ref('');
        const reportSections = ref({});
        const comprehensiveConclusion = ref({});
        const activeTab = ref('');
        const autoWorkflowLoading = ref(false);
        const autoWorkflowResult = ref(null);
        const showAutoWorkflowPanel = ref(false);
        const currentReport = ref(null); // 存储完整的报告对象
        const reportFormat = ref('html'); // 报告格式：html 或 word_document

        // 节点类型映射
        const nodeTypes = ref({});

        // 知识库导入对话框相关数据
        const showKnowledgeBaseDialog = ref(false);
        const knowledgeBaseForm = ref({
            title: '',
            description: '',
            satellite_types: '',
            analysis_types: '',
            tags: '',
            success_rate: 0.85
        });
        const isSavingToKnowledgeBase = ref(false);
        const currentWorkflowData = ref(null); // 存储当前工作流数据

        

        // 知识库管理相关数据
        const showKnowledgeBaseManager = ref(false);
        const knowledgeBaseList = ref([]);
        const knowledgeBaseLoading = ref(false);
        const knowledgeBaseSearch = ref('');
        const knowledgeBaseFilter = ref('all'); // 'all', 'GEO', 'LEO', 'MEO'
        const selectedKnowledgeItem = ref(null);
        const knowledgeBaseDetails = ref(null);


        // 开始调整对话框大小
        const startResize = (event) => {
            console.log('startResize called', event.clientY);
            event.preventDefault();
            event.stopPropagation();
            
            isResizing.value = true;
            resizeStartY.value = event.clientY;
            resizeStartHeight.value = chatPanelHeight.value;
            
            // 添加全局样式，改变光标
            document.body.classList.add('resizing');
            
            // 添加全局鼠标事件监听
            const onMouseMove = (e) => {
                if (!isResizing.value) return;
                
                // 反转deltaY符号：向上拖动增加高度，向下拖动减少高度
                const deltaY = resizeStartY.value - e.clientY;
                // 计算新高度，限制在200-600px之间
                const newHeight = Math.max(200, Math.min(600, resizeStartHeight.value + deltaY));
                
                // 立即更新高度，实现实时拖动效果
                chatPanelHeight.value = newHeight;
                
                // 防止文本选择
                e.preventDefault();
            };
            
            const onMouseUp = () => {
                if (!isResizing.value) return;
                
                isResizing.value = false;
                document.body.classList.remove('resizing');
                
                // 移除事件监听
                document.removeEventListener('mousemove', onMouseMove);
                document.removeEventListener('mouseup', onMouseUp);
                document.removeEventListener('mouseleave', onMouseUp);
            };
            
            // 添加事件监听
            document.addEventListener('mousemove', onMouseMove);
            document.addEventListener('mouseup', onMouseUp);
            document.addEventListener('mouseleave', onMouseUp);
        };

        // 在组件挂载时添加全局事件监听，防止拖动时出现意外
        onMounted(() => {
            // 防止在拖动时出现文本选择
            document.addEventListener('selectstart', (e) => {
                if (isResizing.value) {
                    e.preventDefault();
                }
            });
        });

        // 在组件卸载时清理
        onUnmounted(() => {
            document.body.classList.remove('resizing');
        });


        // 添加节点类型管理方法
        const addNodeType = (nodeTypeData) => {
            nodeTypes.value[nodeTypeData.type] = {
                title: nodeTypeData.title,
                description: nodeTypeData.description,
                category: nodeTypeData.category,
                icon: nodeTypeData.icon
            };

            // 更新画布中已有的该类型节点
            nodes.value.forEach(node => {
                if (node.type === nodeTypeData.type) {
                    node.title = nodeTypeData.title;
                    node.description = nodeTypeData.description;
                }
            });
        };

        const updateNodeType = (nodeTypeData) => {
            if (nodeTypes.value[nodeTypeData.type]) {
                nodeTypes.value[nodeTypeData.type] = {
                    ...nodeTypes.value[nodeTypeData.type],
                    title: nodeTypeData.title,
                    description: nodeTypeData.description,
                    category: nodeTypeData.category,
                    icon: nodeTypeData.icon
                };

                // 更新画布中已有的该类型节点
                nodes.value.forEach(node => {
                    if (node.type === nodeTypeData.type) {
                        node.title = nodeTypeData.title;
                        node.description = nodeTypeData.description;
                    }
                });
            }
        };

        const deleteNodeType = (nodeType) => {
            delete nodeTypes.value[nodeType];
            // 从画布中删除该类型的所有节点
            nodes.value = nodes.value.filter(node => node.type !== nodeType);
        };

        // 获取节点标题
        const getNodeTitle = (type) => {
            const nodeType = nodeTypes.value[type];
            return nodeType?.title || type;
        };

        // 获取节点名称
        // （用于连接显示）
        const getNodeName = (nodeId) => {
            const node = nodes.value.find(n => n.id === nodeId);
            if (!node) return '未知节点';

            const nodeType = nodeTypes.value[node.type];
            return nodeType?.title || node.type;
        };


        // 获取节点描述
        const getNodeDescription = (type) => {
            const nodeType = nodeTypes.value[type];
            return nodeType?.description || '';
        };

        // 检查卫星是否被选中
        const isSatelliteSelected = (satellite) => {
            return selectedSatellites.value.some(s => s.id === satellite.id);
        };


        // 检查数据文件是否被选中
        const isDataFileSelected = (satelliteId, dataType) => {
            const key = `${satelliteId}-${dataType}`;
            return selectedDataFiles.value[key] || false;
        };

        // 选择数据文件
        const selectDataFile = (satellite, dataFile) => {
            const key = `${satellite.id}-${dataFile.data_type}`;
            
            if (selectedDataFiles.value[key]) {
                // 取消选择
                delete selectedDataFiles.value[key];
            } else {
                // 选择
                selectedDataFiles.value[key] = {
                    satelliteId: satellite.id,
                    satelliteName: satellite.name,
                    dataType: dataFile.data_type,
                    filename: dataFile.filename,
                    fileData: dataFile  // 包含完整文件信息
                };
            }
            
            // 更新选中的卫星列表（基于选中的数据文件）
            updateSelectedSatellitesFromDataFiles();
        };

        // 根据选中的数据文件更新卫星列表
        const updateSelectedSatellitesFromDataFiles = () => {
            // 收集所有被选中的数据文件对应的卫星
            const satelliteIds = new Set();
            Object.values(selectedDataFiles.value).forEach(file => {
                if (file.satelliteId) {
                    satelliteIds.add(file.satelliteId);
                }
            });
            
            // 更新selectedSatellites数组
            selectedSatellites.value = Array.from(satelliteIds).map(satelliteId => {
                // 找到卫星对象
                const allSatellites = [...geoSatellites.value, ...leoSatellites.value];
                return allSatellites.find(s => s.id === satelliteId);
            }).filter(Boolean);
        };
        // 切换卫星展开状态
        const toggleSatelliteExpansion = (satellite) => {
            satellite.showDataFiles = !satellite.showDataFiles;
        };

        // 选择卫星
        const selectSatellite = (satellite) => {
            const index = selectedSatellites.value.findIndex(s => s.id === satellite.id);
            if (index >= 0) {
                // 如果已选中，则取消选择
                selectedSatellites.value.splice(index, 1);
            } else {
                // 如果未选中，则添加
                selectedSatellites.value.push(satellite);
            }
        };

        // 获取选中的卫星名称列表
        const getSelectedSatelliteNames = () => {
            return selectedSatellites.value.map(s => s.name).join('、');
        };

        // 获取选中的卫星ID列表
        const getSelectedSatelliteIds = () => {
            return selectedSatellites.value.map(s => s.id);
        };

        // 修改工作流执行参数获取方法
        const getSelectedDataFileIds = () => {
            return Object.values(selectedDataFiles.value).map(file => ({
                satelliteId: file.satelliteId,
                dataType: file.dataType
            }));
        };
        // 拖拽开始
        const dragStart = (type) => {
            event.dataTransfer.setData('type', type);
        };




         // 在画布上添加节点
        const addNode = (type, x, y, customId = null, name = null, description = null) => {
            const id = customId || Date.now().toString();
            // 从 nodeTypes 中获取节点的完整信息
            const nodeTypeInfo = nodeTypes.value[type];

            // 根据参数 Schema 初始化节点默认参数
            const schema = nodeTypeInfo?.parameters_schema || [];
            const parameters = {};
            schema.forEach(field => { parameters[field.name] = field.default; });

            const nodeData = {
                id,
                type,
                x,
                y,
                // 使用 nodeTypes 中的标题和描述
                title: name || nodeTypeInfo?.title || type,
                description: description || nodeTypeInfo?.description || '',
                // 节点参数（来自 Schema 默认值，可在配置面板修改）
                parameters,
                // 统一使用单输入单输出端口
                inputPorts: [{
                    id: 'input',
                    connected: false,
                    connections: []
                }],
                outputPorts: [{
                    id: 'output',
                    connected: false,
                    connections: []
                }],
                executionStatus: 'pending'
            };
            nodes.value.push(nodeData);
            return id;
        };

        // 放置节点
        const onDrop = (event) => {
            const type = event.dataTransfer.getData('type');
            if (!type) return;

            const rect = event.currentTarget.getBoundingClientRect();
            const x = event.clientX - rect.left;
            const y = event.clientY - rect.top;

            addNode(type, x, y);
        };


        // 移除节点方法，确保同时移除相关连接
        const removeNode = (node) => {
            // 移除与该节点相关的所有连接
            connections.value = connections.value.filter(
                conn => conn.source.nodeId !== node.id && conn.target.nodeId !== node.id
            );

            // 移除节点
            nodes.value = nodes.value.filter(n => n.id !== node.id);

            if (selectedNode.value === node) {
                selectedNode.value = null;
            }

            setExecutionStatus('info', '节点已删除');
        };

        // 选择节点
        const selectNode = (node) => {
            // 如果在连接模式下点击节点（非端口），取消连接
            if (connecting.value && connectionSource.value) {
                resetConnection();
                setExecutionStatus('info', '连接已取消');
                return;
            }

            // 正常选择节点逻辑
            if (selectedNode.value === node) {
                // 如果点击的是已选中的节点，取消选择
                selectedNode.value = null;
            } else {
                // 兼容旧工作流/AI生成节点：确保 parameters 存在并补齐 Schema 默认值
                if (!node.parameters || typeof node.parameters !== 'object') {
                    node.parameters = {};
                }
                const schema = nodeTypes.value[node.type]?.parameters_schema || [];
                schema.forEach(field => {
                    if (!(field.name in node.parameters)) {
                        node.parameters[field.name] = field.default;
                    }
                });
                selectedNode.value = node;
            }
        };

        // 当前选中节点的参数 Schema（驱动配置面板渲染）
        const selectedNodeSchema = computed(() => {
            if (!selectedNode.value) return [];
            const t = nodeTypes.value[selectedNode.value.type];
            return (t && t.parameters_schema) ? t.parameters_schema : [];
        });

        // 关闭节点配置面板
        const closeNodeConfig = () => {
            selectedNode.value = null;
        };

        // 将某节点参数重置为 Schema 默认值
        const resetNodeParameters = () => {
            if (!selectedNode.value) return;
            const params = {};
            selectedNodeSchema.value.forEach(field => { params[field.name] = field.default; });
            selectedNode.value.parameters = params;
            setExecutionStatus('info', '参数已重置为默认值');
        };

        // 开始连接
        const startConnection = (node) => {
            // 检查节点是否有输出端口
            if (!node.outputPorts || node.outputPorts.length === 0) {
                setExecutionStatus('error', '该节点没有输出端口');
                return;
            }

            connecting.value = true;
            connectionSource.value = {
                node: node,
                portType: 'output'
            };

            setExecutionStatus('info', '请点击目标节点的输入端口完成连接');

            // 添加视觉反馈：高亮可连接的节点
            nodes.value.forEach(n => {
                if (n.id !== node.id && n.inputPorts && n.inputPorts.length > 0) {
                    n.connectingHighlight = true;
                }
            });
        };

        const onOutputPortClick = (node) => {
            event.stopPropagation(); // 阻止事件冒泡
            if (connecting.value) {
                // 如果已经在连接中，取消当前连接
                resetConnection();
                return;
            }
            startConnection(node);
        };

        const onInputPortClick = (node) => {
            event.stopPropagation(); // 阻止事件冒泡
            if (connecting.value && connectionSource.value) {
                completeConnection(node);
            }
        };

        const completeConnection = (targetNode) => {
            const source = connectionSource.value;
            // 验证源节点和目标节点
            if (!source || !source.node || !targetNode) {
                setExecutionStatus('error', '连接数据不完整');
                resetConnection();
                return;
            }

            // 检查是否连接到自身
            if (source.node.id === targetNode.id) {
                setExecutionStatus('error', '不能将节点连接到自身');
                resetConnection();
                return;
            }

            // 检查目标节点是否有输入端口
            if (!targetNode.inputPorts || targetNode.inputPorts.length === 0) {
                setExecutionStatus('error', '目标节点没有输入端口');
                resetConnection();
                return;
            }

            // 检查是否已存在相同连接
            const existingConnection = connections.value.find(conn =>
                conn.source.nodeId === source.node.id &&
                conn.target.nodeId === targetNode.id
            );

            if (existingConnection) {
                setExecutionStatus('error', '连接已存在');
                resetConnection();
                return;
            }

            // 创建新连接
            const connection = {
                id: `conn-${Date.now()}`,
                source: {
                    nodeId: source.node.id,
                    portType: 'output'
                },
                target: {
                    nodeId: targetNode.id,
                    portType: 'input'
                },
                type: 'sequential',
                active: false
            };

            connections.value.push(connection);
            resetConnection();
            setExecutionStatus('success', '连接创建成功');
        };

        const resetConnection = () => {
            connecting.value = false;
            connectionSource.value = null;
            // 清除所有节点的连接高亮
            nodes.value.forEach(node => {
                node.connectingHighlight = false;
            });
        };

        // 添加键盘ESC键取消连接功能
        const handleKeydown = (event) => {
            if (event.key === 'Escape' && connecting.value) {
                resetConnection();
                setExecutionStatus('info', '连接已取消');
            }
        };

        // 从后端获取卫星数据
        const fetchSatellites = async () => {
            try {
                const response = await axios.get('/api/satellite/list');
                if (response.data.status === 'success') {
                    const satellites = response.data.satellites;
                    
                    // 为每个卫星添加showDataFiles属性（如果不存在）
                    satellites.forEach(satellite => {
                        if (typeof satellite.showDataFiles === 'undefined') {
                            satellite.showDataFiles = false; // 默认不展开
                        }
                        // 确保dataFiles存在（后端返回）
                        satellite.dataFiles = satellite.dataFiles || [];
                    });
                    
                    geoSatellites.value = satellites.filter(sat => sat.type === 'GEO');
                    leoSatellites.value = satellites.filter(sat => sat.type === 'LEO');
                    
                    // 只在成功获取时清除任何错误状态
                    setExecutionStatus('success', '卫星列表已更新');
                } else {
                    console.error('获取卫星列表失败:', response.data.message);
                    // ... 其他错误处理代码
                }
            } catch (error) {
                console.error('获取卫星列表出错:', error);
                // 出错时显示错误信息，但不清空现有数据
                setExecutionStatus('error', `网络错误: ${error.message}`);
                
                // 保留现有数据，只有在完全空的情况下才使用默认数据
                if (geoSatellites.value.length === 0 && leoSatellites.value.length === 0) {
                    console.warn('卫星列表为空，使用演示数据');
                    geoSatellites.value = [
                        { id: 'GEO-001', name: '风云四号', dataFiles: [] },
                        { id: 'GEO-002', name: '北斗-G1', dataFiles: [] },
                        { id: 'GEO-003', name: '通信卫星三号', dataFiles: [] },
                        { id: 'GEO-004', name: '高分七号', dataFiles: [] }
                    ];
                    leoSatellites.value = [
                        { id: 'LGO-001', name: '天宫空间站', dataFiles: [] },
                        { id: 'LGO-002', name: '星峰-124', dataFiles: [] },
                        { id: 'LGO-003', name: '海狸三号', dataFiles: [] },
                        { id: 'LGO-004', name: '环氧卫星', dataFiles: [] },
                        { id: 'LGO-005', name: '遥感二十九号', dataFiles: [] }
                    ];
                    setExecutionStatus('warning', '正在使用演示数据，请检查网络连接');
                }
            }
        };


        // 从后端获取节点类型列表
        const fetchNodeTypes = async () => {
            try {
                const response = await axios.get('/api/nodes/list');
                if (response.data.status === 'success') {
                    const nodes = response.data.nodes;
                    
                    // 清空现有nodeTypes
                    const newTypes = {};
                    
                    // 智能分类函数
                    const classifyAlgorithm = (nodeType, nodeName) => {
                        const type = nodeType.toLowerCase();
                        const name = nodeName.toLowerCase();
                        
                        // 1. 数据采集与读取节点
                        if (type.includes('data') && (
                            type.includes('collect') || 
                            type.includes('acquire') || 
                            type.includes('read') ||        // 新增：识别读取器
                            type.includes('loader') ||      // 新增：识别加载器  
                            type.includes('classifier') ||  // 新增：识别分类器
                            type.includes('extractor')   // 新增：识别提取器

                        )) {
                            return { category: 'data', icon: 'fas fa-database' };
                        } else if (type.includes('process') || type.includes('standard') || 
                                type.includes('filter') || type.includes('outlier') ||
                                type.includes('sigma')) {
                            return { category: 'processing', icon: 'fas fa-filter' };
                        } else if (type.includes('analy') || type.includes('detect') || 
                                type.includes('trend') || type.includes('correl')) {
                            return { category: 'analysis', icon: 'fas fa-chart-line' };
                        } else if (type.includes('report') || type.includes('generate')) {
                            return { category: 'report', icon: 'fas fa-file-alt' };
                        } else if (type.includes('eval') || type.includes('performance')) {
                            return { category: 'analysis', icon: 'fas fa-chart-bar' };
                        } else {
                            return { category: 'processing', icon: 'fas fa-filter' };
                        }
                    };
                                        
                    // 遍历节点，构建nodeTypes对象
                    nodes.forEach(node => {
                        const classification = classifyAlgorithm(node.type, node.name);
                        
                        newTypes[node.type] = {
                            title: node.name,
                            description: node.description,
                            category: classification.category,
                            icon: classification.icon,
                            isDynamic: node.is_dynamic || false,
                            parameters_schema: node.parameters_schema || []
                        };
                    });
                    
                    // 更新nodeTypes
                    nodeTypes.value = newTypes;
                    
                    console.log('节点类型已动态加载:', Object.keys(newTypes).length, '个节点');
                    setExecutionStatus('success', `加载了 ${Object.keys(newTypes).length} 个算法节点`);
                }
            } catch (error) {
                console.error('获取节点类型失败:', error);
                setExecutionStatus('error', '加载节点类型失败');
            }
        };

        // 在组件挂载时添加键盘事件监听并获取卫星数据
        onMounted(() => {
            document.addEventListener('keydown', handleKeydown);
            fetchSatellites();
            fetchNodeTypes();
        });


        // 添加刷新节点类型的方法
        const refreshNodeTypes = () => {
            fetchNodeTypes();
            setExecutionStatus('info', '正在刷新算法节点列表...');
        };


        // 在组件卸载时移除事件监听
        onUnmounted(() => {
            document.removeEventListener('keydown', handleKeydown);
        });

        const getInputConnectionCount = (node) => {
            if (!node || !node.id) return 0;

            return connections.value.filter(conn => {
                // 确保conn.target存在且包含nodeId
                return conn.target && conn.target.nodeId === node.id;
            }).length;
        };

        const getOutputConnectionCount = (node) => {
            if (!node || !node.id) return 0;

            return connections.value.filter(conn => {
                // 确保conn.source存在且包含nodeId
                return conn.source && conn.source.nodeId === node.id;
            }).length;
        };

        // 修改连接路径计算方法，适应单端口
        const calculateSequentialPath = (connection) => {
            const sourceNode = nodes.value.find(n => n.id === connection.source.nodeId);
            const targetNode = nodes.value.find(n => n.id === connection.target.nodeId);

            if (!sourceNode || !targetNode) return '';

            // 起点：源节点右侧中心
            const startX = sourceNode.x + 100;
            const startY = sourceNode.y + 40;

            // 终点：目标节点左侧中心
            const endX = targetNode.x;
            const endY = targetNode.y + 40;

            // 计算同一目标节点的多个连接的偏移
            const targetConnections = connections.value.filter(conn =>
                conn.target.nodeId === targetNode.id
            );
            const connectionIndex = targetConnections.findIndex(conn =>
                conn.id === connection.id
            );
            const offset = (connectionIndex - (targetConnections.length - 1) / 2) * 8;

            // 贝塞尔曲线
            const controlX1 = startX + (endX - startX) * 0.5;
            const controlX2 = startX + (endX - startX) * 0.5;

            return `M ${startX} ${startY} C ${controlX1} ${startY}, ${controlX2} ${endY + offset}, ${endX} ${endY + offset}`;
        };

        const calculateParallelPath = (connection) => {
            // 对于单端口设计，并行连接也使用类似计算
            return calculateSequentialPath(connection);
        };

        // 简化连接线类名获取方法
        const getConnectionClass = (connection) => {
            return {
                'active': connection.active
            };
        };

        // 更新连接key生成方法
        const getConnectionKey = (connection, index) => {
            return `conn-${connection.source.nodeId}-${connection.target.nodeId}-${index}`;
        };


        // 添加连接激活方法，用于执行时的可视化反馈
        const activateConnection = (connectionId) => {
            const connection = connections.value.find(conn => conn.id === connectionId);
            if (connection) {
                connection.active = true;
            }
        };

        const deactivateConnection = (connectionId) => {
            const connection = connections.value.find(conn => conn.id === connectionId);
            if (connection) {
                connection.active = false;
            }
        };

        // 添加获取节点连接的方法
        const getNodeConnections = (nodeId) => {
            return connections.value.filter(conn =>
                conn.source.nodeId === nodeId || conn.target.nodeId === nodeId
            );
        };




        // 新增端口样式计算方法
        const getInputPortStyle = (node, portIndex) => {
            const portCount = node.inputPorts.length;
            const spacing = 40; // 端口间距
            const startY = 25 - ((portCount - 1) * spacing) / 2;

            return {
                top: `${startY + portIndex * spacing}px`
            };
        };

        const getOutputPortStyle = (node, portIndex) => {
            const portCount = node.outputPorts.length;
            const spacing = 40;
            const startY = 25 - ((portCount - 1) * spacing) / 2;

            return {
                top: `${startY + portIndex * spacing}px`
            };
        };

        // 新增节点状态管理
        const getNodeStatusClass = (node) => {
            return node.executionStatus || 'pending';
        };

        const getStatusIcon = (status) => {
            const iconMap = {
                'pending': 'fas fa-clock',
                'running': 'fas fa-spinner fa-spin',
                'success': 'fas fa-check-circle',
                'completed': 'fas fa-check-circle',
                'error': 'fas fa-exclamation-circle'
            };
            return iconMap[status] || 'fas fa-question';
        };

        const getStatusText = (status) => {
            const textMap = {
                'pending': '等待',
                'running': '执行中',
                'success': '完成',
                'completed': '完成',
                'error': '错误'
            };
            return textMap[status] || status;
        };

        // 后端状态 -> 前端节点 executionStatus 标准词汇
        const mapNodeStatus = (status) => {
            const map = {
                'running': 'running',
                'success': 'success',
                'completed': 'success',
                'error': 'error',
                'unknown': 'error'
            };
            return map[status] || 'pending';
        };

        // 画布拖动相关变量
        let isPanning = false;
        let startX, startY;
        let currentTranslateX = 0;
        let currentTranslateY = 0;
        let initialTranslateX = 0;
        let initialTranslateY = 0;

        // 开始画布拖动（鼠标中键或Ctrl+左键）
        const startPan = (event) => {
            // 检查是否是中键点击或Ctrl+左键点击
            if (!(event.button === 1 || (event.button === 0 && event.ctrlKey))) return;
            
            isPanning = true;
            startX = event.clientX;
            startY = event.clientY;
            initialTranslateX = currentTranslateX;
            initialTranslateY = currentTranslateY;
            
            // 更改光标样式
            document.body.style.cursor = 'grabbing';
            event.preventDefault(); // 防止默认的拖拽行为
        };

        // 画布拖动中
        const duringPan = (event) => {
            if (!isPanning) return;
            
            const dx = event.clientX - startX;
            const dy = event.clientY - startY;
            currentTranslateX = initialTranslateX + dx;
            currentTranslateY = initialTranslateY + dy;
            
            // 应用变换到画布容器
            const canvasContainer = document.querySelector('.workflow-canvas');
            if (canvasContainer) {
                canvasContainer.style.transform = `translate(${currentTranslateX}px, ${currentTranslateY}px)`;
            }
        };

        // 结束画布拖动
        const endPan = () => {
            if (!isPanning) return;
            isPanning = false;
            document.body.style.cursor = '';
        };

        // 动态调整画布大小以适应节点位置
        const adjustCanvasSize = () => {
            const canvasContainer = document.querySelector('.workflow-canvas');
            if (!canvasContainer) return;

            // 计算所有节点的边界
            let minX = 0, minY = 0, maxX = 800, maxY = 600; // 默认大小

            nodes.value.forEach(node => {
                minX = Math.min(minX, node.x);
                minY = Math.min(minY, node.y);
                maxX = Math.max(maxX, node.x + 150); // 节点宽度约150px
                maxY = Math.max(maxY, node.y + 80);  // 节点高度约80px
            });

            // 添加一些边距
            minX -= 100;
            minY -= 100;
            maxX += 300; // 增加右边距，方便拖动节点到边缘
            maxY += 200; // 增加底边距，方便拖动节点到边缘

            // 设置画布大小，最小值为当前容器大小和计算大小的最大值
            const containerRect = canvasContainer.parentElement.getBoundingClientRect();
            const newWidth = Math.max(containerRect.width, maxX - minX);
            const newHeight = Math.max(containerRect.height, maxY - minY);

            canvasContainer.style.width = newWidth + 'px';
            canvasContainer.style.height = newHeight + 'px';

            // 保持当前的平移状态
            canvasContainer.style.transform = `translate(${currentTranslateX}px, ${currentTranslateY}px)`;

            // 更新网格背景位置
            canvasContainer.style.backgroundPosition = `${-currentTranslateX % 20}px ${-currentTranslateY % 20}px`;
        };

        // 创建SVG网格背景
        const createGridBackground = () => {
            const canvasContainer = document.querySelector('.workflow-canvas');
            if (!canvasContainer) return;

            // 移除现有的SVG网格（如果存在）
            const existingSvg = canvasContainer.querySelector('.grid-svg');
            if (existingSvg) {
                existingSvg.remove();
            }

            // 创建SVG元素
            const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
            svg.setAttribute('class', 'grid-svg');
            svg.setAttribute('width', '100%');
            svg.setAttribute('height', '100%');
            svg.setAttribute('style', 'position: absolute; top: 0; left: 0; pointer-events: none; z-index: 0;');

            // 创建pattern
            const pattern = document.createElementNS('http://www.w3.org/2000/svg', 'pattern');
            pattern.setAttribute('id', 'grid-pattern');
            pattern.setAttribute('width', '20');
            pattern.setAttribute('height', '20');
            pattern.setAttribute('patternUnits', 'userSpaceOnUse');

            // 水平线
            const horizontalLine = document.createElementNS('http://www.w3.org/2000/svg', 'path');
            horizontalLine.setAttribute('d', 'M 0 1 L 20 1');
            horizontalLine.setAttribute('fill', 'none');
            horizontalLine.setAttribute('stroke', '#eee');
            horizontalLine.setAttribute('stroke-width', '1');

            // 垂直线
            const verticalLine = document.createElementNS('http://www.w3.org/2000/svg', 'path');
            verticalLine.setAttribute('d', 'M 1 0 L 1 20');
            verticalLine.setAttribute('fill', 'none');
            verticalLine.setAttribute('stroke', '#eee');
            verticalLine.setAttribute('stroke-width', '1');

            pattern.appendChild(horizontalLine);
            pattern.appendChild(verticalLine);
            svg.appendChild(pattern);

            // 创建rect使用pattern
            const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
            rect.setAttribute('width', '100%');
            rect.setAttribute('height', '100%');
            rect.setAttribute('fill', 'url(#grid-pattern)');

            svg.appendChild(rect);
            canvasContainer.appendChild(svg);
        };

        // 在画布大小调整后重新创建网格
        const updateGridBackground = () => {
            setTimeout(() => {
                createGridBackground();
            }, 100);
        };

        // 监听节点变化，动态调整画布大小
        watch(nodes, () => {
            // 延迟执行以确保DOM更新完成
            setTimeout(() => {
                adjustCanvasSize();
                updateGridBackground();
            }, 0);
        }, { deep: true });

        // 初始化时调整画布大小
        onMounted(() => {
            document.addEventListener('keydown', handleKeydown);
            fetchSatellites();
            fetchNodeTypes();
            
            // 添加画布拖动事件监听器
            const canvas = document.querySelector('.workflow-canvas');
            if (canvas) {
                canvas.addEventListener('mousedown', startPan);
                document.addEventListener('mousemove', duringPan);
                document.addEventListener('mouseup', endPan);
                document.addEventListener('mouseleave', endPan); // 处理鼠标离开窗口的情况
            }

            // 初始调整画布大小和网格
            setTimeout(() => {
                adjustCanvasSize();
                createGridBackground();
            }, 100);
        });

        // 开始拖动节点
        const startDrag = (node, event) => {
            // 如果正在连接中，不允许拖动
            if (connecting.value) {
                event.preventDefault();
                setExecutionStatus('info', '请先完成或取消当前连接');
                return;
            }

            // 阻止事件冒泡，避免触发画布点击事件
            event.stopPropagation();

            const startX = event.clientX;
            const startY = event.clientY;
            const startNodeX = node.x;
            const startNodeY = node.y;

            // 添加拖拽中样式
            const nodeElement = event.target.closest('.node');
            if (nodeElement) {
                nodeElement.classList.add('dragging');
            }

            const onMouseMove = (e) => {
                const deltaX = e.clientX - startX;
                const deltaY = e.clientY - startY;
                node.x = startNodeX + deltaX;
                node.y = startNodeY + deltaY;

                // 防止节点拖出画布边界（可选）
                node.x = Math.max(0, node.x);
                node.y = Math.max(0, node.y);
            };

            const onMouseUp = () => {
                // 移除拖拽中样式
                if (nodeElement) {
                    nodeElement.classList.remove('dragging');
                }

                document.removeEventListener('mousemove', onMouseMove);
                document.removeEventListener('mouseup', onMouseUp);
                document.removeEventListener('mouseleave', onMouseUp); // 鼠标离开窗口时也要结束拖拽
            };

            // 添加鼠标移动和释放事件监听器
            document.addEventListener('mousemove', onMouseMove);
            document.addEventListener('mouseup', onMouseUp);
            document.addEventListener('mouseleave', onMouseUp); // 处理鼠标移出窗口的情况

            event.preventDefault();
        };

        // 获取连接线样式
        const getConnectionStyle = (connection) => {
            const sourceNode = nodes.value.find(n => n.id === connection.source);
            const targetNode = nodes.value.find(n => n.id === connection.target);

            if (!sourceNode || !targetNode) return {};

            const x1 = sourceNode.x + 150; // 节点宽度 + 连接点偏移
            const y1 = sourceNode.y + 40;  // 节点高度的一半
            const x2 = targetNode.x;
            const y2 = targetNode.y + 40;

            const length = Math.sqrt(Math.pow(x2 - x1, 2) + Math.pow(y2 - y1, 2));
            const angle = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI;

            return {
                left: x1 + 'px',
                top: y1 + 'px',
                width: length + 'px',
                transform: `rotate(${angle}deg)`
            };
        };

        // 添加连接状态管理
        const connectionStatus = ref('idle'); // idle, connecting, error

        // 监控连接状态变化
        watch(connecting, (newVal) => {
            if (newVal) {
                connectionStatus.value = 'connecting';
                // 添加连接模式提示
                addSystemMessage('连接模式：点击输出端口开始连接，点击输入端口完成连接，按ESC取消');
            } else {
                connectionStatus.value = 'idle';
            }
        });

        // 添加连接状态获取方法
        const getConnectionStatusText = () => {
            const statusMap = {
                'idle': '就绪',
                'connecting': '连接模式 - 请选择目标节点输入端口',
                'error': '连接错误'
            };
            return statusMap[connectionStatus.value] || '未知状态';
        };


        // 修正连接路径计算方法，确保从输出端连接到输入端
        const calculateConnectionPath = (connection) => {
            const sourceNode = nodes.value.find(n => n.id === connection.source.nodeId);
            const targetNode = nodes.value.find(n => n.id === connection.target.nodeId);

            if (!sourceNode || !targetNode) return '';

            // 起点：源节点输出端口（右侧）
            const startX = sourceNode.x + 100; // 节点宽度100px
            const startY = sourceNode.y + 40;  // 节点中心

            // 终点：目标节点输入端口（左侧）
            const endX = targetNode.x;
            const endY = targetNode.y + 40;

            // 计算控制点，创建平滑曲线
            const controlX1 = startX + Math.max(50, (endX - startX) * 0.5);
            const controlX2 = endX - Math.max(50, (endX - startX) * 0.5);

            return `M ${startX} ${startY} C ${controlX1} ${startY}, ${controlX2} ${endY}, ${endX} ${endY}`;
        };

        // 获取箭头样式
        const getArrowStyle = (connection) => {
            const targetNode = nodes.value.find(n => n.id === connection.target);

            if (!targetNode) return {};

            return {
                left: (targetNode.x - 8) + 'px',
                top: (targetNode.y + 40 - 5) + 'px'
            };
        };

        const saveWorkflow = async () => {
            if (!workflowName.value) {
                setExecutionStatus('error', '请输入工作流名称');
                return;
            }

            if (nodes.value.length === 0) {
                setExecutionStatus('error', '画布中没有工作流可保存');
                return;
            }

            // 构建工作流数据
            const workflowData = {
                name: workflowName.value,
                satellite_ids: getSelectedSatelliteIds(),
                nodes: nodes.value.map(node => ({
                    id: node.id,
                    type: node.type,
                    x: node.x,
                    y: node.y,
                    title: node.title,
                    description: node.description
                })),
                connections: connections.value.map(conn => ({
                    id: conn.id,
                    source: conn.source,
                    target: conn.target,
                    type: conn.type,
                    active: false
                }))
            };

            // 存储当前工作流数据
            currentWorkflowData.value = workflowData;

            // 设置对话框中的默认值
            knowledgeBaseForm.value = {
                title: workflowName.value,
                description: `从画布保存的工作流: ${workflowName.value}`,
                satellite_types: getInferredSatelliteTypes(),
                analysis_types: getInferredAnalysisTypes(),
                tags: getInferredTags(),
                success_rate: 0.85
            };

            // 打开知识库导入对话框
            showKnowledgeBaseDialog.value = true;
        };


        const saveToKnowledgeBase = async () => {
            if (!currentWorkflowData.value) {
                setExecutionStatus('error', '没有工作流数据');
                return;
            }

            // 验证表单
            if (!knowledgeBaseForm.value.title.trim()) {
                setExecutionStatus('error', '请输入标题');
                return;
            }

            if (!knowledgeBaseForm.value.description.trim()) {
                setExecutionStatus('error', '请输入描述');
                return;
            }

            isSavingToKnowledgeBase.value = true;

            try {
                setExecutionStatus('info', '正在导入工作流到知识库...', 'fas fa-spinner fa-spin');

                const response = await axios.post('/api/knowledge-base/import-workflow', {
                    workflow_data: currentWorkflowData.value,
                    title: knowledgeBaseForm.value.title,
                    description: knowledgeBaseForm.value.description,
                    satellite_types: knowledgeBaseForm.value.satellite_types,
                    analysis_types: knowledgeBaseForm.value.analysis_types,
                    tags: knowledgeBaseForm.value.tags,
                    success_rate: parseFloat(knowledgeBaseForm.value.success_rate)
                });

                if (response.data.status === 'success') {
                    setExecutionStatus('success', 
                        `工作流已成功导入知识库 (ID: ${response.data.knowledge_id})`, 
                        'fas fa-check-circle'
                    );
                    addSystemMessage(`工作流 "${knowledgeBaseForm.value.title}" 已成功导入知识库`);
                    
                    // 关闭对话框
                    showKnowledgeBaseDialog.value = false;
                    currentWorkflowData.value = null;
                } else {
                    setExecutionStatus('error', response.data.message, 'fas fa-exclamation-circle');
                }
            } catch (error) {
                console.error('导入工作流到知识库出错:', error);
                setExecutionStatus('error', 
                    '导入工作流到知识库出错: ' + (error.response?.data?.message || error.message), 
                    'fas fa-exclamation-circle'
                );
            } finally {
                isSavingToKnowledgeBase.value = false;
            }
        };


        const closeKnowledgeBaseDialog = () => {
            showKnowledgeBaseDialog.value = false;
            currentWorkflowData.value = null;
            knowledgeBaseForm.value = {
                title: '',
                description: '',
                satellite_types: '',
                analysis_types: '',
                tags: '',
                success_rate: 0.85
            };
            isSavingToKnowledgeBase.value = false;
        };



        // 推断卫星类型
        const getInferredSatelliteTypes = () => {
            const types = new Set();
            selectedSatellites.value.forEach(satellite => {
                if (satellite.type === 'GEO') {
                    types.add('GEO');
                } else if (satellite.type === 'LEO') {
                    types.add('LEO');
                }
            });
            return Array.from(types).join(',') || '通用';
        };

        // 推断分析类型
        const getInferredAnalysisTypes = () => {
            const types = new Set();
            nodes.value.forEach(node => {
                const nodeType = node.type;
                if (nodeType.includes('data')) {
                    types.add('数据分析');
                } else if (nodeType.includes('trend')) {
                    types.add('趋势分析');
                } else if (nodeType.includes('correlation')) {
                    types.add('相关性分析');
                } else if (nodeType.includes('anomaly')) {
                    types.add('异常检测');
                } else if (nodeType.includes('performance')) {
                    types.add('性能评估');
                } else if (nodeType.includes('report')) {
                    types.add('报告生成');
                }
            });
            return Array.from(types).join(',') || '通用分析';
        };

        // 推断标签
        const getInferredTags = () => {
            const tags = ['画布保存', workflowName.value];
            
            // 添加卫星类型标签
            selectedSatellites.value.forEach(satellite => {
                if (satellite.type === 'GEO') {
                    tags.push('高轨卫星');
                } else if (satellite.type === 'LEO') {
                    tags.push('低轨卫星');
                }
            });
            
            // 添加节点类型标签
            nodes.value.forEach(node => {
                tags.push(node.type);
            });
            
            // 去重并限制数量
            return Array.from(new Set(tags)).slice(0, 10).join(',');
        };

        const saveWorkflowWithConfirmation = async () => {
            if (!workflowName.value) {
                setExecutionStatus('error', '请输入工作流名称');
                return;
            }

            if (nodes.value.length === 0) {
                setExecutionStatus('error', '画布中没有工作流可保存');
                return;
            }

            const confirmed = confirm(
                `确定要将工作流 "${workflowName.value}" 保存到知识库吗？\n\n` +
                `卫星数量: ${selectedSatellites.value.length}\n` +
                `节点数量: ${nodes.value.length}\n` +
                `连接数量: ${connections.value.length}`
            );

            if (!confirmed) {
                setExecutionStatus('info', '用户取消保存操作');
                return;
            }

            // 调用保存函数
            await saveWorkflow();
        };




        // 设置执行状态
        const setExecutionStatus = (type, message, icon = null) => {
            executionStatus.value = {
                type,
                message,
                icon: icon || (type === 'success' ? 'fas fa-check-circle' :
                              type === 'error' ? 'fas fa-exclamation-circle' :
                              'fas fa-info-circle')
            };

            // 5秒后清除状态信息
            if (type !== 'info') {
                setTimeout(() => {
                    executionStatus.value = null;
                }, 5000);
            }
        };

        // 显示帮助
        const showHelp = () => {
            alert('帮助信息：\n1. 从右侧选择算法拖到中间画布\n2. 点击节点右侧的连接点并连接到其他节点\n3. 选择左侧的卫星\n4. 点击运行按钮执行工作流');
        };

        // 显示设置
        const showSettings = () => {
            alert('设置功能尚未实现');
        };

        // 显示用户面板
        const showUserPanel = () => {
            alert('用户面板功能尚未实现');
        };

        // 加载初始工作流
        const loadInitialWorkflow = async () => {
            try {
                setExecutionStatus('info', '正在加载初始工作流...');
                
                // 从服务器加载初始工作流文件
                const response = await axios.get('/api/workflow/history/初始工作流.json');
                
                if (response.data.status === 'success') {
                    // 使用现有的 loadWorkflowData 方法加载工作流
                    loadWorkflowData(response.data.workflow);
                    setExecutionStatus('success', '初始工作流加载成功');
                    addSystemMessage('初始工作流已加载到画布，您可以在此基础上进行修改。');
                } else {
                    setExecutionStatus('warning', '未找到初始工作流文件，画布将为空');
                    addSystemMessage('未找到初始工作流文件，您可以手动添加节点或使用AI生成工作流。');
                }
            } catch (error) {
                console.error('加载初始工作流失败:', error);
                setExecutionStatus('warning', '加载初始工作流失败，画布将为空');
                addSystemMessage('加载初始工作流失败，您可以手动添加节点或使用AI生成工作流。');
            }
        };

        const closeReport = () => {
            showReport.value = false;
            reportLoading.value = false;
            reportError.value = null;

            // 添加一些调试信息
            console.log('关闭报告模态框');
        };

        // 下载报告
        const downloadReport = () => {
            console.log('下载报告，当前报告格式:', reportFormat.value, '报告对象:', currentReport.value);
            
            if (!currentReport.value) {
                alert('没有可下载的报告');
                return;
            }
            
            // Word文档报告处理
            if (reportFormat.value === 'word_document') {
                const fileInfo = currentReport.value.report_file;
                let url = null;
                let filename = (fileInfo && fileInfo.filename) || null;
                if (filename) {
                    url = `/api/reports/${encodeURIComponent(filename)}`;
                } else if (fileInfo && fileInfo.url) {
                    url = fileInfo.url;
                    const m = url.match(/[^/]+\.docx$/i);
                    if (m) filename = m[0];
                }
                if (!url) {
                    alert('无法获取Word报告文件信息');
                    return;
                }
                filename = filename || `report_${Date.now()}.docx`;
                console.log('下载 Word 报告:', url, 'filename=', filename);
                // 用 fetch+Blob+a.click 触发下载，100% 由我们控制文件名
                fetch(url)
                    .then(resp => {
                        if (!resp.ok) throw new Error('HTTP ' + resp.status);
                        return resp.blob();
                    })
                    .then(blob => {
                        const blobUrl = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = blobUrl;
                        a.download = filename;
                        document.body.appendChild(a);
                        a.click();
                        document.body.removeChild(a);
                        setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
                    })
                    .catch(err => alert('下载失败: ' + err.message));
            }
            // HTML报告处理
            else if (currentReport.value.report_type === 'workflow_report') {
                // 对于HTML报告，可以将其保存为HTML文件或使用打印功能
                const reportContent = currentReport.value.report_content;
                if (reportContent) {
                    // 创建Blob并下载
                    const blob = new Blob([reportContent], { type: 'text/html' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `报告_${new Date().toISOString().slice(0,10)}.html`;
                    document.body.appendChild(a);
                    a.click();
                    document.body.removeChild(a);
                    URL.revokeObjectURL(url);
                } else {
                    alert('报告内容为空');
                }
            }
            // 多卫星报告处理
            else if (currentReport.value.report_type === 'multi_satellite') {
                // 可以将报告内容转换为PDF或HTML
                alert('多卫星报告下载功能正在开发中，请稍后重试。');
            }
            else {
                alert('该报告格式暂不支持直接下载');
            }
        };


        // 添加辅助函数
        const calculateOverallScore = (satelliteReports) => {
            if (!satelliteReports) return 0;

            const scores = Object.values(satelliteReports)
                .map(report => report.conclusion?.overall_score || 0)
                .filter(score => score > 0);

            return scores.length > 0 ? Math.round(scores.reduce((a, b) => a + b) / scores.length) : 0;
        };

        const generateKeyRecommendations = (satelliteReports) => {
            if (!satelliteReports) return [];

            const allRecommendations = [];
            Object.values(satelliteReports).forEach(report => {
                if (report.conclusion?.key_recommendations) {
                    allRecommendations.push(...report.conclusion.key_recommendations);
                }
            });

            // 去重并返回前5条
            return [...new Set(allRecommendations)].slice(0, 5);
        };

        // 获取标签页标题
        const getTabTitle = (key) => {
            const titleMap = {
                'comparison': '多星对比',
                'conclusion': '综合结论',
                'word_document': 'Word文档报告',
                'word_document_report': 'Word文档报告',
                'workflow_report': '工作流报告',
                'daily': '日常报告',
                'anomaly': '异常报告',
                'comprehensive': '综合报告'
            };
            
            // 如果是卫星ID，尝试获取卫星名称
            if (key.length === 24 && /^[0-9a-fA-F]+$/.test(key)) { // 假设是MongoDB ObjectId格式
                const satellite = selectedSatellites.value.find(s => s.id === key);
                return satellite ? satellite.name : `卫星 ${key.slice(-6)}`;
            }
            
            return titleMap[key] || key;
        };



        const getStatusClass = (status) => {
            const statusMap = {
                '优秀': 'excellent',
                '良好': 'good',
                '一般': 'good',
                '需关注': 'poor',
                'success': 'success',
                'warning': 'warning',
                'error': 'error'
            };

            return statusMap[status] || '';
        };

        const formatReportContent = (content) => {

            // 如果是Word报告，直接返回内容（因为已经包含完整的HTML结构）
            if (content.includes('word-report-container')) {
                return content;
            }
            // 简单处理Markdown格式
            return content
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/\*(.*?)\*/g, '<em>$1</em>')
                .replace(/^# (.*$)/gm, '<h1>$1</h1>')
                .replace(/^## (.*$)/gm, '<h2>$1</h2>')
                .replace(/^### (.*$)/gm, '<h3>$1</h3>')
                .replace(/\n/g, '<br>');
        };

        // 聊天消息专用的轻量 Markdown 渲染（先转义 HTML 防 XSS，再应用有限标记）
        const formatChatMarkdown = (text) => {
            if (!text) return '';
            // 1) 转义 HTML 特殊字符
            let s = String(text)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;');
            // 2) 行内代码 `code`
            s = s.replace(/`([^`]+?)`/g, '<code>$1</code>');
            // 3) 加粗 **text** 和斜体 *text*（先粗后斜，避免冲突）
            s = s.replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>')
                 .replace(/(^|[^*])\*([^*\n]+?)\*(?!\*)/g, '$1<em>$2</em>');
            // 4) 标题 #/##/###（行首）
            s = s.replace(/^### (.*)$/gm, '<strong>$1</strong>')
                 .replace(/^## (.*)$/gm, '<strong>$1</strong>')
                 .replace(/^# (.*)$/gm, '<strong>$1</strong>');
            // 5) 无序列表 - / * / •  → 圆点
            s = s.replace(/^\s*[-*•]\s+(.*)$/gm, '• $1');
            // 6) 换行
            s = s.replace(/\n/g, '<br>');
            return s;
        };


        // 从工作流结果中提取报告生成节点的输出
        const extractReportFromWorkflowResults = (results) => {
            if (!results) return null;
            
            console.log('开始从工作流结果中提取报告');
            console.log('工作流结果结构:', results);
            
            // 1. 确定工作流结果的位置（保持不变）
            let workflowResults = null;
            
            // 检查是否是新的数据结构（包含 workflow_result）
            if (results.workflow_result) {
                workflowResults = results.workflow_result;
                console.log('使用新的数据结构: results.workflow_result');
            } 
            // 检查是否是旧的数据结构（按卫星ID分组）
            else if (typeof results === 'object' && !Array.isArray(results)) {
                // 可能是旧的数据结构，尝试查找第一个卫星的结果
                const firstSatelliteId = Object.keys(results)[0];
                if (firstSatelliteId && results[firstSatelliteId] && results[firstSatelliteId].result) {
                    workflowResults = results[firstSatelliteId].result;
                    console.log('使用旧的数据结构: results[satelliteId].result');
                } else {
                    // 如果都不是，直接使用 results
                    workflowResults = results;
                    console.log('直接使用 results 作为工作流结果');
                }
            } else {
                workflowResults = results;
                console.log('直接使用 results 作为工作流结果');
            }
            
            if (!workflowResults) {
                console.log('未找到工作流结果');
                return null;
            }
            
            console.log('工作流节点结果:', workflowResults);
            
            // 2. 遍历所有节点，查找报告生成节点
            for (const nodeId in workflowResults) {
                const nodeResult = workflowResults[nodeId];
                console.log(`检查节点 ${nodeId}:`, nodeResult);
                
                // 检查节点执行状态
                if (nodeResult.execute_status !== 'success' || !nodeResult.result) {
                    console.log(`节点 ${nodeId} 执行状态不是 success 或没有结果，跳过`);
                    continue;
                }
                
                // 检查节点类型
                const nodeType = (nodeResult.type || '').toLowerCase();
                const isReportNode = nodeType.includes('report') || 
                                    nodeType.includes('genericreport');
                
                if (!isReportNode) {
                    console.log(`节点 ${nodeId} 类型 ${nodeType} 不是报告生成节点，跳过`);
                    continue;
                }
                
                console.log(`找到报告生成节点: ${nodeType}, 节点ID: ${nodeId}`);
                console.log('节点结果结构:', nodeResult.result);
                
                const resultData = nodeResult.result;
                
                // ========== 新增：处理Word文档报告 ==========
                // 检查是否是Word文档报告（根据新的GenericReportGenerator输出）
                if (resultData.data && resultData.data.report_type === 'word_document') {
                    console.log('检测到Word文档报告');
                    const reportData = resultData.data;
                    
                    // 构建报告下载链接
                    const reportUrl = `/api/reports/${encodeURIComponent(reportData.filename)}`;
                    const fileSizeMB = reportData.file_size ? (reportData.file_size / (1024 * 1024)).toFixed(2) : '未知';
                    
                    // 创建包含下载链接和信息的HTML内容
                    const reportContentHTML = `
        <div class="word-report-container">
            <div class="alert alert-info">
                <i class="fas fa-file-word"></i> 此报告已生成Word文档格式，您可以通过下方按钮下载查看完整报告。
            </div>
            
            <h3><i class="fas fa-file-alt"></i> Word文档报告信息</h3>
            <table class="table table-bordered">
                <tbody>
                    <tr>
                        <td style="width: 120px;"><strong>报告标题</strong></td>
                        <td>${reportData.report_title || '卫星数据分析报告'}</td>
                    </tr>
                    <tr>
                        <td><strong>文件名</strong></td>
                        <td><code>${reportData.filename}</code></td>
                    </tr>
                    <tr>
                        <td><strong>文件大小</strong></td>
                        <td>${fileSizeMB} MB</td>
                    </tr>
                    <tr>
                        <td><strong>生成时间</strong></td>
                        <td>${new Date(reportData.timestamp || new Date()).toLocaleString()}</td>
                    </tr>
                    <tr>
                        <td><strong>报告章节</strong></td>
                        <td>${reportData.sections_generated ? 
                            `统计分析: ${reportData.sections_generated.statistical || 0}个, 可视化: ${reportData.sections_generated.visualization || 0}个` : 
                            '未记录'}</td>
                    </tr>
                    <tr>
                        <td><strong>存储路径</strong></td>
                        <td><code>${reportData.report_path || '未知'}</code></td>
                    </tr>
                </tbody>
            </table>
            
            <div class="report-actions mb-4">
                <a href="${reportUrl}" class="btn btn-primary btn-lg mr-3" download="${reportData.filename}">
                    <i class="fas fa-download"></i> 下载Word报告
                </a>
                <button class="btn btn-secondary btn-lg mr-3" onclick="window.open('${reportUrl}', '_blank')">
                    <i class="fas fa-external-link-alt"></i> 在新窗口打开
                </button>
                <button class="btn btn-info btn-lg" onclick="showWordReportHelp()">
                    <i class="fas fa-question-circle"></i> 查看使用说明
                </button>
            </div>
            
            <div class="card">
                <div class="card-header">
                    <h5 class="mb-0">报告预览</h5>
                </div>
                <div class="card-body">
                    <p class="text-muted">
                        <i class="fas fa-info-circle"></i> 由于浏览器限制，Word文档无法直接在此预览。
                        您可以将报告下载到本地后，使用以下软件打开：
                    </p>
                    <ul>
                        <li><strong>Microsoft Word</strong> (推荐)</li>
                        <li><strong>WPS Office</strong> (免费)</li>
                        <li><strong>Google Docs</strong> (在线)</li>
                        <li><strong>LibreOffice</strong> (开源)</li>
                    </ul>
                    <p class="text-muted">
                        <small>提示：报告中包含了完整的统计分析表格、可视化图片和详细的分析结论。</small>
                    </p>
                </div>
            </div>
            
            ${reportData.summary ? `
            <div class="mt-4">
                <h5><i class="fas fa-list-alt"></i> 报告摘要</h5>
                <div class="alert alert-light">
                    ${typeof reportData.summary === 'object' ? JSON.stringify(reportData.summary) : reportData.summary}
                </div>
            </div>
            ` : ''}
        </div>

        <script>
        function showWordReportHelp() {
            alert('Word文档报告使用说明：\\n\\n1. 点击"下载Word报告"按钮将文件保存到本地\\n2. 使用Microsoft Word或其他办公软件打开\\n3. 报告中包含：\\n   - 统计分析表格\\n   - 可视化图片\\n   - 详细的分析结论\\n\\n如需在线预览，可将文件上传到Google Docs或Office Online。');
        }
        </script>
                    `;
                    
                    return {
                        report_content: reportContentHTML,
                        report_type: 'workflow_report',
                        report_format: 'word_document', // 新增字段，用于标识报告格式
                        report_file: {
                            path: reportData.report_path,
                            filename: reportData.filename,
                            url: reportUrl,
                            size: reportData.file_size,
                            sections: reportData.sections_generated
                        },
                        report_sections: {
                            word_document_report: {
                                report_content: reportContentHTML,
                                summary: `Word文档报告: ${reportData.filename} (${fileSizeMB} MB)`
                            }
                        },
                        conclusion: {
                            overall_status: 'success',
                            overall_score: reportData.quality_score || 85,
                            assessment: 'Word文档报告生成成功，包含完整的分析和可视化内容',
                            key_recommendations: [
                                '报告已保存为Word文档，便于打印和分发',
                                `文件已保存至: ${reportData.report_path}`,
                                '建议下载后使用专业办公软件查看完整格式'
                            ]
                        }
                    };
                }
                
                // ========== 原有的报告处理逻辑（保持不变） ==========
                // 3. 处理多输入节点结果
                if (resultData.metadata && resultData.metadata.processing_mode === 'multi_input') {
                    console.log('这是一个多输入报告生成节点');
                    
                    // ... [原有的多输入节点处理代码保持不变，但需要在返回对象中添加 report_format: 'html'] ...
                    // 在返回对象中添加: report_format: 'html'
                }
                
                // 4. 处理单输入节点结果（HTML报告）
                else if (resultData.data && resultData.data.report_content) {
                    console.log('这是一个单输入报告生成节点');
                    const reportData = resultData.data;
                    
                    return {
                        report_content: reportData.report_content,
                        report_type: 'workflow_report',
                        report_format: 'html', // 明确标识为HTML格式
                        report_sections: {
                            workflow_report: {
                                report_content: reportData.report_content,
                                summary: `来自工作流节点 ${nodeType} 的报告`
                            }
                        },
                        conclusion: {
                            overall_status: 'success',
                            overall_score: 85,
                            assessment: '工作流报告生成成功',
                            key_recommendations: [
                                '报告已从工作流中直接生成',
                                '无需额外调用报告生成接口'
                            ]
                        }
                    };
                }
                // 5. 处理其他可能的报告格式
                else if (resultData.report_content) {
                    console.log('直接从结果中提取 report_content');
                    
                    return {
                        report_content: resultData.report_content,
                        report_type: 'workflow_report',
                        report_format: 'html', // 明确标识为HTML格式
                        report_sections: {
                            workflow_report: {
                                report_content: resultData.report_content,
                                summary: `来自工作流节点 ${nodeType} 的报告`
                            }
                        },
                        conclusion: {
                            overall_status: 'success',
                            overall_score: 85,
                            assessment: '工作流报告生成成功',
                            key_recommendations: [
                                '报告已从工作流中直接生成'
                            ]
                        }
                    };
                }
            }
            
            console.log('未找到有效的报告生成节点输出');
            return null;
        };



        // 处理和显示报告
        const processAndDisplayReport = (report, satelliteCount, nodeCount) => {
            console.log('处理报告，格式:', report.report_format, '类型:', report.report_type);
            
            // 存储完整的报告对象
            currentReport.value = report;
            reportFormat.value = report.report_format || 'html';
            
            // 设置报告标题
            reportTitle.value = satelliteCount > 1 ? 
                `多卫星分析报告 - 共${satelliteCount}颗卫星` : 
                `卫星分析报告`;
            
            reportTime.value = new Date().toLocaleString();
            
            // 处理报告数据 - 首先检查是否为Word文档报告
            if (report.report_format === 'word_document') {
                console.log('处理Word文档报告');
                // Word文档报告结构
                reportSections.value = report.report_sections || {};
                comprehensiveConclusion.value = report.conclusion || {
                    overall_status: 'success',
                    overall_score: 85,
                    assessment: 'Word文档报告生成成功',
                    key_recommendations: [
                        '报告已保存为Word文档，便于打印和分发',
                        '建议下载后使用专业办公软件查看完整格式'
                    ]
                };
                // 设置活动标签页为第一个section
                activeTab.value = Object.keys(report.report_sections || {})[0] || 'conclusion';
            }
            else if (report.report_type === 'multi_satellite') {
                // 多卫星报告结构
                reportSections.value = report.satellite_reports || {};
                comprehensiveConclusion.value = {
                    overall_status: report.comparison_section?.overall_assessment?.includes('成功') ? '优秀' :
                                report.comparison_section?.overall_assessment?.includes('失败') ? '需关注' : '良好',
                    overall_score: calculateOverallScore(report.satellite_reports),
                    assessment: report.comparison_section?.overall_assessment || '多卫星分析完成',
                    key_recommendations: generateKeyRecommendations(report.satellite_reports)
                };
                activeTab.value = 'comparison';
            } else if (report.report_type === 'workflow_report') {
                // 工作流报告结构
                reportSections.value = report.report_sections || {};
                
                // 处理多输入报告的特殊情况
                if (report.conclusion && report.conclusion.assessment && report.conclusion.assessment.includes('多输入')) {
                    // 这是一个多输入报告
                    comprehensiveConclusion.value = {
                        overall_status: 'success',
                        overall_score: report.conclusion.overall_score || 85,
                        assessment: report.conclusion.assessment || '多输入报告生成成功',
                        key_recommendations: report.conclusion.key_recommendations || [
                            '多输入处理完成',
                            `共执行了 ${nodeCount} 个分析节点`
                        ]
                    };
                } else {
                    // 普通工作流报告
                    comprehensiveConclusion.value = report.conclusion || {
                        overall_status: 'success',
                        overall_score: 85,
                        assessment: '工作流执行成功，报告已生成',
                        key_recommendations: [
                            '工作流执行完成',
                            `共执行了 ${nodeCount} 个分析节点`
                        ]
                    };
                }
                
                activeTab.value = Object.keys(report.report_sections || {})[0] || 'conclusion';
            } else {
                // 单卫星报告结构（保持兼容）
                reportSections.value = report.report_sections || {};
                comprehensiveConclusion.value = report.conclusion || {};
                activeTab.value = Object.keys(report.report_sections || {})[0] || 'conclusion';
            }
            
            // 添加分析完成消息
            addAssistantMessage(`分析完成！共处理了 ${nodeCount} 个分析节点，分析了 ${satelliteCount} 颗卫星。`);
        };




        

        // 修改runWorkflow方法，改为调用generateReport
//        const runWorkflow = () => {
//            generateReport();
//        };
        const runWorkflow = async () => {
            console.log('开始生成报告');

            if (selectedSatellites.value.length === 0) {
                console.error('未选择卫星');
                setExecutionStatus('error', '请先选择卫星');
                return;
            }

            if (nodes.value.length === 0) {
                console.error('工作流没有节点');
                setExecutionStatus('error', '工作流没有节点');
                return;
            }

            // 展开对话框
            chatCollapsed.value = false;

            // 添加系统消息
            addSystemMessage(`开始对 ${getSelectedSatelliteNames()} 执行分析工作流`);

            reportLoading.value = true;
            reportError.value = null;
            showReport.value = true;

            try {
                console.log('准备发送工作流执行请求');


                // 工作流数据部分
                const selectedData = getSelectedDataFileIds();
                if (selectedData.length === 0) {
                    setExecutionStatus('error', '请选择至少一个数据文件');
                    reportLoading.value = false;
                    return;
                }

                // 重置所有节点状态为等待
                nodes.value.forEach(n => { n.executionStatus = 'pending'; });

                const workflowData = {
                    name: workflowName.value,
                    data_files: selectedData,  // 改为传递数据文件信息
                    nodes: nodes.value,
                    connections: connections.value,
                    // 各节点参数 {nodeId: {param: value}}，传给后端算法 execute
                    node_parameters: Object.fromEntries(
                        nodes.value.map(n => [n.id, n.parameters || {}])
                    )
                };

                console.log('选中的数据文件详细信息:', JSON.stringify(selectedData, null, 2));
                console.log('发送的工作流数据:', JSON.stringify(workflowData, null, 2));

                // 1. 启动异步执行任务，拿到 task_id
                const startResp = await axios.post('/api/workflow/execute_async', workflowData);
                if (!startResp.data || startResp.data.status !== 'success' || !startResp.data.task_id) {
                    const msg = (startResp.data && startResp.data.message) || '任务启动失败';
                    reportError.value = msg;
                    addAssistantMessage(`工作流启动失败：${msg}`);
                    reportLoading.value = false;
                    return;
                }
                const taskId = startResp.data.task_id;
                currentTaskId.value = taskId;
                console.log('工作流任务已启动, task_id =', taskId);

                // 2. 建立 SSE 连接，实时接收节点状态
                if (workflowEventSource) {
                    workflowEventSource.close();
                    workflowEventSource = null;
                }
                workflowEventSource = new EventSource('/api/workflow/stream/' + taskId);

                workflowEventSource.onmessage = (e) => {
                    let ev;
                    try {
                        ev = JSON.parse(e.data);
                    } catch (_) {
                        return;
                    }

                    if (ev.type === 'node_start' || ev.type === 'node_complete') {
                        const fe = mapNodeStatus(ev.status);
                        const node = nodes.value.find(n => n.id === ev.node_id);
                        if (node) node.executionStatus = fe;
                        const tip = ev.message ? ` — ${ev.message}` : '';
                        addSystemMessage(`${ev.node_title || ev.node_id}: ${getStatusText(fe)}${tip}`);
                    } else if (ev.type === 'workflow_complete') {
                        if (workflowEventSource) { workflowEventSource.close(); workflowEventSource = null; }
                        // 注意：onmessage 是同步事件循环，立即在此发 fetch 会与 SSE close 产生
                        // 网络层竞态（HTTP/1.1 连接复用未释放），导致 fetch/axios 卡死数十秒。
                        // setTimeout 200ms 让浏览器先完成 SSE 连接清理。
                        setTimeout(() => finishWorkflow(taskId), 200);
                    } else if (ev.type === 'workflow_error') {
                        if (workflowEventSource) { workflowEventSource.close(); workflowEventSource = null; }
                        reportError.value = ev.message || '工作流执行出错';
                        addAssistantMessage(`工作流执行失败：${ev.message || ''}`);
                        reportLoading.value = false;
                    }
                };

                workflowEventSource.onerror = () => {
                    console.warn('SSE 连接出错或关闭');
                    if (workflowEventSource) { workflowEventSource.close(); workflowEventSource = null; }
                    // 同样 200ms 延迟，让浏览器先释放 SSE 连接资源
                    setTimeout(() => finishWorkflow(taskId, true), 200);
                };
            } catch (error) {
                console.error('生成报告过程中出错:', error);
                if (error.response) {
                    reportError.value = `服务器错误: ${error.response.status}`;
                    addAssistantMessage(`服务器错误: ${error.response.status}`);
                } else if (error.request) {
                    reportError.value = '无法连接到服务器';
                    addAssistantMessage('无法连接到服务器，请检查网络连接');
                } else {
                    reportError.value = `发生错误: ${error.message}`;
                    addAssistantMessage(`发生错误: ${error.message}`);
                }
                reportLoading.value = false;
            }
        };

        // 工作流执行完成后：拉取最终结果并渲染报告
        const finishWorkflow = async (taskId, silentIfRunning = false) => {
            try {
                const resp = await axios.get('/api/workflow/result/' + taskId);
                const data = resp.data;

                // 任务尚未完成（兜底路径触发过早）
                if (resp.status === 202 || (data && data.status === 'running')) {
                    if (!silentIfRunning) {
                        reportError.value = '任务尚未完成，请稍后重试';
                        reportLoading.value = false;
                    }
                    return;
                }

                if (data && data.status === 'error') {
                    reportError.value = data.message || '工作流执行出错';
                    addAssistantMessage(`工作流执行失败：${data.message || ''}`);
                    return;
                }

                // 1. 优先使用工作流中报告生成节点的输出
                const workflowReport = extractReportFromWorkflowResults(data.results);
                if (workflowReport) {
                    console.log('使用工作流中的报告生成节点输出');
                    processAndDisplayReport(workflowReport, selectedSatellites.value.length, nodes.value.length);
                } else {
                    // 2. 没有报告节点 → 调用综合报告接口
                    console.log('工作流中没有报告生成节点，调用综合报告接口');
                    const reportData = {
                        workflow_results: data.results || {},
                        satellite_info: selectedSatellites.value
                    };
                    const reportResponse = await axios.post('/api/report/comprehensive', reportData);
                    if (reportResponse.data.status === 'success') {
                        processAndDisplayReport(reportResponse.data.report, selectedSatellites.value.length, nodes.value.length);
                    } else {
                        reportError.value = reportResponse.data.message;
                        addAssistantMessage(`报告生成过程中遇到问题：${reportResponse.data.message}`);
                    }
                }
            } catch (error) {
                // 兜底路径下静默失败（任务可能确实还没好）
                if (silentIfRunning) {
                    console.warn('finishWorkflow 兜底拉取失败:', error.message);
                    return;
                }
                console.error('拉取工作流结果出错:', error);
                reportError.value = `发生错误: ${error.message}`;
                addAssistantMessage(`发生错误: ${error.message}`);
            } finally {
                console.log('报告生成过程结束');
                reportLoading.value = false;
            }
        };




        // 添加事件监听器，确保点击遮罩层可以关闭模态框
        const handleClickOutside = (event) => {
            if (showReport.value && event.target.classList.contains('report-modal-overlay')) {
                closeReport();
            }
        };

        // 添加画布拖动事件监听器
        onMounted(() => {
            document.addEventListener('keydown', handleKeydown);
            fetchSatellites();
            fetchNodeTypes();
            
            // 添加画布拖动事件监听器
            const canvas = document.querySelector('.workflow-canvas');
            if (canvas) {
                canvas.addEventListener('mousedown', startPan);
                document.addEventListener('mousemove', duringPan);
                document.addEventListener('mouseup', endPan);
                document.addEventListener('mouseleave', endPan);
            }

            // 加载初始工作流（延迟500ms，等待节点类型加载完成）
            setTimeout(() => {
                loadInitialWorkflow();
            }, 500);

            // 初始调整画布大小和网格
            setTimeout(() => {
                adjustCanvasSize();
                createGridBackground();
            }, 100);
        });

        // 移除事件监听器
        onUnmounted(() => {
            document.removeEventListener('keydown', handleKeydown);

            // 关闭可能存在的 SSE 连接
            if (workflowEventSource) {
                workflowEventSource.close();
                workflowEventSource = null;
            }

            // 移除画布拖动事件监听器
            const canvas = document.querySelector('.workflow-canvas');
            if (canvas) {
                canvas.removeEventListener('mousedown', startPan);
                document.removeEventListener('mousemove', duringPan);
                document.removeEventListener('mouseup', endPan);
                document.removeEventListener('mouseleave', endPan);
            }
        });


        const debugReportState = () => {
            console.log('报告状态调试:');
            console.log('showReport:', showReport.value);
            console.log('reportLoading:', reportLoading.value);
            console.log('reportError:', reportError.value);
            console.log('reportTitle:', reportTitle.value);
        };

        // 大模型对话相关方法
        const toggleChat = () => {
            chatCollapsed.value = !chatCollapsed.value;
        };

        const clearChat = () => {
            chatMessages.value = [
                {
                    type: 'assistant',
                    content: '对话已清空。请问有什么可以帮助您的？',
                    timestamp: new Date()
                }
            ];
        };

        // 添加思考消息的方法
        const addThinkingMessage = (content) => {
            chatMessages.value.push({
                type: 'thinking',
                content: content,
                timestamp: new Date()
            });

            // 滚动到底部
            setTimeout(() => {
                const chatBody = document.querySelector('.chat-body');
                if (chatBody) {
                    chatBody.scrollTop = chatBody.scrollHeight;
                }
            }, 100);
        };


        //大模型发送消息
        const sendMessage = async () => {
            if (!userInput.value.trim()) return;

            // 添加用户消息
            addUserMessage(userInput.value);

            const message = userInput.value;
            userInput.value = '';

            // 检测是否是工作流生成请求
            if (message.includes('分析') || message.includes('诊断') || message.includes('评估') ||
                message.includes('检测') || message.includes('报告')) {

                // 如果有选择卫星，自动生成工作流 - 修复这里
                if (selectedSatellites.value.length > 0) {  // 改为检查数组长度
                    addAssistantMessage("检测到分析需求，正在为您自动生成工作流...");
                    generateAutoWorkflow(message);
                    return;
                }
            }

            // 否则进行普通对话（流式：逐字展示思考过程 + 答案）
            isAssistantTyping.value = true;

            // 占位助手消息：reasoning 思考、content 答案，均增量追加
            const aiMsg = reactive({
                type: 'assistant',
                content: '',
                reasoning: '',
                thinkingCollapsed: false,
                streaming: true,
                statusHint: '',
                timestamp: new Date()
            });
            chatMessages.value.push(aiMsg);
            scrollChatToBottom();

            try {
                const resp = await fetch('/api/chat/stream', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        message: message,
                        satellite: selectedSatellites.value.length > 0 ? selectedSatellites.value[0] : null,
                        satellites: selectedSatellites.value,
                        workflow: workflowName.value
                    })
                });

                if (!resp.ok || !resp.body) {
                    throw new Error('HTTP ' + resp.status);
                }

                const reader = resp.body.getReader();
                const decoder = new TextDecoder();
                let buf = '';
                let firstEvent = true;

                while (true) {
                    const { value, done } = await reader.read();
                    if (done) break;
                    buf += decoder.decode(value, { stream: true });

                    let idx;
                    while ((idx = buf.indexOf('\n\n')) >= 0) {
                        const frame = buf.slice(0, idx).trim();
                        buf = buf.slice(idx + 2);
                        if (!frame || frame.startsWith(':')) continue;   // 保活注释
                        if (!frame.startsWith('data:')) continue;
                        let ev;
                        try { ev = JSON.parse(frame.slice(5).trim()); } catch (_) { continue; }

                        if (firstEvent) { isAssistantTyping.value = false; firstEvent = false; }

                        if (ev.type === 'reasoning') {
                            aiMsg.reasoning += ev.delta;
                        } else if (ev.type === 'content') {
                            aiMsg.content += ev.delta;
                        } else if (ev.type === 'status') {
                            // 重试提示：临时显示，下次正式输出会覆盖
                            aiMsg.statusHint = ev.message;
                        } else if (ev.type === 'done') {
                            aiMsg.statusHint = '';
                            aiMsg.streaming = false;
                            if (aiMsg.reasoning) aiMsg.thinkingCollapsed = true;  // 思考完成后自动折叠
                        } else if (ev.type === 'error') {
                            aiMsg.statusHint = '';
                            aiMsg.streaming = false;
                            if (!aiMsg.content) aiMsg.content = ev.message || 'AI服务出错';
                        }
                        scrollChatToBottom();
                    }
                }
                aiMsg.streaming = false;
            } catch (error) {
                isAssistantTyping.value = false;
                aiMsg.streaming = false;
                if (!aiMsg.content) aiMsg.content = '抱歉，暂时无法连接到AI服务。请稍后重试。';
                console.error('Error:', error);
            }
        };

        // 折叠/展开某条助手消息的思考过程
        const toggleThinking = (message) => {
            message.thinkingCollapsed = !message.thinkingCollapsed;
        };

        // 聊天区滚动到底部
        const scrollChatToBottom = () => {
            setTimeout(() => {
                const chatBody = document.querySelector('.chat-body');
                if (chatBody) chatBody.scrollTop = chatBody.scrollHeight;
            }, 50);
        };

        const addUserMessage = (content) => {
            chatMessages.value.push({
                type: 'user',
                content: content,
                timestamp: new Date()
            });

            // 滚动到底部
            setTimeout(() => {
                const chatBody = document.querySelector('.chat-body');
                if (chatBody) {
                    chatBody.scrollTop = chatBody.scrollHeight;
                }
            }, 100);
        };

        const addAssistantMessage = (content) => {
            chatMessages.value.push({
                type: 'assistant',
                content: content,
                timestamp: new Date()
            });

            // 滚动到底部
            setTimeout(() => {
                const chatBody = document.querySelector('.chat-body');
                if (chatBody) {
                    chatBody.scrollTop = chatBody.scrollHeight;
                }
            }, 100);
        };

        const addSystemMessage = (content) => {
            chatMessages.value.push({
                type: 'system',
                content: content,
                timestamp: new Date()
            });

            // 滚动到底部
            setTimeout(() => {
                const chatBody = document.querySelector('.chat-body');
                if (chatBody) {
                    chatBody.scrollTop = chatBody.scrollHeight;
                }
            }, 100);
        };

        const formatTime = (timestamp) => {
            return timestamp.toLocaleTimeString('zh-CN', {
                hour: '2-digit',
                minute: '2-digit'
            });
        };

        // AI自动生成工作流方法
        const generateAutoWorkflow = async (analysisRequest) => {
            if (selectedSatellites.value.length === 0) {
                setExecutionStatus('error', '请先选择卫星');
                return;
            }

            if (!analysisRequest.trim()) {
                setExecutionStatus('error', '请输入分析需求');
                return;
            }

            autoWorkflowLoading.value = true;
            showAutoWorkflowPanel.value = true;

            try {
                const response = await axios.post('/api/workflow/auto-generate', {
                    analysis_request: analysisRequest,
                    satellite_ids: getSelectedSatelliteIds() // 改为 satellite_ids 数组
                });

                if (response.data.status === 'success') {
                    autoWorkflowResult.value = response.data;
                    const workflowPlan = response.data.workflow_plan;

                    // 清空现有节点和连接
                    nodes.value = [];
                    connections.value = [];

                    // 显示思考过程
                    if (response.data.thinking_process) {
                        for (const step of response.data.thinking_process) {
                            addSystemMessage(step.content);
                            await new Promise(resolve => setTimeout(resolve, 500));
                        }
                    }

                     //计算画布中心点和布局参数
                    const canvas = document.querySelector('.workflow-canvas');
                    const canvasWidth = canvas ? canvas.clientWidth : 1200;
                    const canvasHeight = canvas ? canvas.clientHeight : 500;

                    const centerX = canvasWidth / 2;
                    const centerY = canvasHeight / 2;

                    // 布局参数
                    const HORIZONTAL_SPACING = 400;  // 水平间距
                    const VERTICAL_SPACING = 150;    // 垂直间距
                    const START_X = 150;             // 起始X坐标
                    const START_Y = 100;             // 起始Y坐标


                    // 创建节点映射表，便于后续连接
                    const nodeMap = {};
                    // 优化：按节点类型分组计算位置
                    const nodeGroups = {
                        'data': [],      // 数据相关节点
                        'analysis': [],  // 分析节点
                        'report': []     // 报告节点
                    };
                    // 将节点按类型分组
                    workflowPlan.nodes.forEach(node => {
                        if (node.type.includes('data')) {
                            nodeGroups.data.push(node);
                        } else if (node.type.includes('report')) {
                            nodeGroups.report.push(node);
                        } else {
                            nodeGroups.analysis.push(node);
                        }
                    });



                    // 逐个添加节点（带延迟效果）
                    for (let i = 0; i < workflowPlan.nodes.length; i++) {
                        await new Promise(resolve => setTimeout(resolve, 500));
                        const node = workflowPlan.nodes[i];
                        // 智能计算节点位置
                        let x, y;
                        // 根据节点类型和索引计算位置
                        if (node.type.includes('data')) {
                            // 数据节点放在左侧
                            const dataIndex = nodeGroups.data.findIndex(n => n.id === node.id);
                            x = START_X;
                            y = START_Y + dataIndex * VERTICAL_SPACING;
                        } else if (node.type.includes('report')) {
                            // 报告节点放在右侧
                            const reportIndex = nodeGroups.report.findIndex(n => n.id === node.id);
                            x = START_X + 3 * HORIZONTAL_SPACING;
                            y = START_Y + reportIndex * VERTICAL_SPACING;
                        } else {
                            // 分析节点放在中间，并行节点垂直排列
                            const analysisIndex = nodeGroups.analysis.findIndex(n => n.id === node.id);
                            x = START_X + HORIZONTAL_SPACING;

                            // 如果是并行分支，垂直排列
                            const isParallel = workflowPlan.connections.some(conn =>
                                conn.source.nodeId === node.id && conn.type === 'parallel'
                            );

                            if (isParallel) {
                                y = centerY + (analysisIndex - nodeGroups.analysis.length / 2) * VERTICAL_SPACING;
                            } else {
                                y = START_Y + analysisIndex * VERTICAL_SPACING;
                            }
                        }

                        const nodeId = addNode(
                            node.type,
                            x,
                            y,
                            node.id,
                            node.name,
                            node.description
                        );

                        // 保存节点ID映射
                        nodeMap[node.id] = nodeId;

                        addSystemMessage(`✓ 添加节点: ${node.name} - ${node.description}`);
                    }

                    // 逐个添加连接（带延迟效果）
                    if (workflowPlan.connections && workflowPlan.connections.length > 0) {
                        addSystemMessage('🔗 开始建立节点连接...');

                        for (let i = 0; i < workflowPlan.connections.length; i++) {
                            await new Promise(resolve => setTimeout(resolve, 300));
                            const conn = workflowPlan.connections[i];

                            // 获取源节点和目标节点的实际ID
                            const sourceNodeId = nodeMap[conn.source];
                            const targetNodeId = nodeMap[conn.target];

                            if (sourceNodeId && targetNodeId) {
                                // 查找节点对象
                                const sourceNode = nodes.value.find(n => n.id === sourceNodeId);
                                const targetNode = nodes.value.find(n => n.id === targetNodeId);

                                if (sourceNode && targetNode) {
                                    // 创建连接
                                    const connection = {
                                        id: `conn-${Date.now()}-${i}`,
                                        source: {
                                            nodeId: sourceNodeId,
                                            portType: 'output'
                                        },
                                        target: {
                                            nodeId: targetNodeId,
                                            portType: 'input'
                                        },
                                        type: 'sequential',
                                        active: false
                                    };

                                    connections.value.push(connection);
                                    addSystemMessage(`→ 建立连接: ${getNodeName(sourceNodeId)} → ${getNodeName(targetNodeId)}`);
                                }
                            }
                        }
                    } else {
                        // 如果没有明确的连接信息，根据节点类型自动推断连接
                        addSystemMessage('🔗 根据节点类型自动推断连接关系...');
                        await createConnectionsByType(nodes.value);
                    }

                    // 自动设置工作流名称
                    workflowName.value = `AI生成-${workflowPlan.workflow_type}-多卫星`;

                    // 生成详细的工作流构建描述
                    const workflowDesc = generateWorkflowDescription(workflowPlan);
                    addAssistantMessage(workflowDesc);
                                // 添加提示消息，告诉用户可以手动运行
                    addAssistantMessage("工作流已生成完成！请检查工作流节点和连接，确认无误后点击运行按钮执行分析。");


                } else {
                    setExecutionStatus('error', response.data.message);
                    addAssistantMessage(`工作流生成失败：${response.data.message}`);
                }
            } catch (error) {
                console.error('自动工作流生成失败:', error);
                setExecutionStatus('error', '自动工作流生成失败');
                addAssistantMessage('抱歉，自动工作流生成失败，请稍后重试。');
            } finally {
                autoWorkflowLoading.value = false;
            }

        };


        // 根据节点类型自动推断连接关系
        const createConnectionsByType = async (generatedNodes) => {
            // 按常见工作流顺序排序节点类型
            const typeOrder = {
                'data-analysis': 1,
                'data-standardization': 2,
                'trend-analysis': 3,
                'correlation-analysis': 3, // 与趋势分析同级
                'anomaly-detection': 4,
                'performance-evaluation': 4, // 与异常检测同级
                'report-daily': 5,
                'report-anomaly': 5
            };

            // 按类型排序节点
            const sortedNodes = [...generatedNodes].sort((a, b) => {
                const orderA = typeOrder[a.type] || 99;
                const orderB = typeOrder[b.type] || 99;
                return orderA - orderB;
            });

            // 创建顺序连接
            for (let i = 0; i < sortedNodes.length - 1; i++) {
                await new Promise(resolve => setTimeout(resolve, 200));

                const currentNode = sortedNodes[i];
                const nextNode = sortedNodes[i + 1];

                // 检查是否应该连接（避免将同级分析节点连接）
                const currentOrder = typeOrder[currentNode.type] || 99;
                const nextOrder = typeOrder[nextNode.type] || 99;

                if (nextOrder > currentOrder) {
                    // 创建连接
                    const connection = {
                        id: `conn-auto-${Date.now()}-${i}`,
                        source: {
                            nodeId: currentNode.id,
                            portType: 'output'
                        },
                        target: {
                            nodeId: nextNode.id,
                            portType: 'input'
                        },
                        type: 'sequential',
                        active: false
                    };

                    connections.value.push(connection);
                    addSystemMessage(`→ 自动连接: ${getNodeName(currentNode.id)} → ${getNodeName(nextNode.id)}`);
                }
            }

            // 特别处理并行分支情况
            await createParallelBranches(generatedNodes);
        };

        //  创建并行分支连接
        const createParallelBranches = async (generatedNodes) => {
            // 查找数据标准化节点（通常是并行分支的起点）
            const standardizationNode = generatedNodes.find(node => node.type === 'data-standardization');

            if (!standardizationNode) return;

            // 查找可能并行执行的分析节点
            const analysisNodes = generatedNodes.filter(node =>
                ['trend-analysis', 'correlation-analysis', 'anomaly-detection', 'performance-evaluation'].includes(node.type)
            );

            // 如果只有一个分析节点，不需要创建并行分支
            if (analysisNodes.length <= 1) return;

            addSystemMessage('创建并行分析分支...');

            // 为每个分析节点创建从数据标准化节点的连接
            for (let i = 0; i < analysisNodes.length; i++) {
                await new Promise(resolve => setTimeout(resolve, 200));

                const analysisNode = analysisNodes[i];

                // 检查是否已存在连接
                const existingConnection = connections.value.find(conn =>
                    conn.source.nodeId === standardizationNode.id &&
                    conn.target.nodeId === analysisNode.id
                );

                if (!existingConnection) {
                    const connection = {
                        id: `conn-branch-${Date.now()}-${i}`,
                        source: {
                            nodeId: standardizationNode.id,
                            portType: 'output'
                        },
                        target: {
                            nodeId: analysisNode.id,
                            portType: 'input'
                        },
                        type: 'parallel',
                        branchIndex: i,
                        active: false
                    };

                    connections.value.push(connection);
                    addSystemMessage(`→ 创建分支: ${getNodeName(standardizationNode.id)} → ${getNodeName(analysisNode.id)}`);
                }
            }

            //  连接分析节点到报告节点
            await connectAnalysesToReports(generatedNodes, analysisNodes);
        };


        // 连接分析节点到报告节点
        const connectAnalysesToReports = async (generatedNodes, analysisNodes) => {
            // 查找报告节点
            const reportNodes = generatedNodes.filter(node =>
                node.type.startsWith('report-')
            );

            if (reportNodes.length === 0) return;

            addSystemMessage(' 连接分析结果到报告生成...');

            for (const reportNode of reportNodes) {
                // 为每个报告节点连接到所有分析节点
                for (let i = 0; i < analysisNodes.length; i++) {
                    await new Promise(resolve => setTimeout(resolve, 150));

                    const analysisNode = analysisNodes[i];

                    // 检查是否已存在连接
                    const existingConnection = connections.value.find(conn =>
                        conn.source.nodeId === analysisNode.id &&
                        conn.target.nodeId === reportNode.id
                    );

                    if (!existingConnection) {
                        const connection = {
                            id: `conn-report-${Date.now()}-${i}`,
                            source: {
                                nodeId: analysisNode.id,
                                portType: 'output'
                            },
                            target: {
                                nodeId: reportNode.id,
                                portType: 'input'
                            },
                            type: 'sequential',
                            active: false
                        };

                        connections.value.push(connection);
                        addSystemMessage(`→ 结果汇总: ${getNodeName(analysisNode.id)} → ${getNodeName(reportNode.id)}`);
                    }
                }
            }
        };

        // 添加生成详细描述的函数
        const generateWorkflowDescription = (workflowPlan) => {
            const nodeCount = workflowPlan.nodes.length;
            const connectionCount = connections.value.length;
            const satelliteCount = selectedSatellites.value.length;
            const workflowType = workflowPlan.workflow_type || '自定义';
            const description = workflowPlan.description || '';

            let message = `🎯 **${workflowType}工作流构建完成！**\n\n`;
            message += `📋 **工作流描述**: ${description}\n\n`;
            message += `🔢 **工作流结构**: ${nodeCount}个节点, ${connectionCount}个连接\n\n`;
            message += `🔄 **执行流程**:\n\n`;

            workflowPlan.nodes.forEach((node, index) => {
                message += `${index + 1}. **${node.name}** (${node.type})\n`;
                message += `   📝 ${node.description}\n\n`;
            });

            message += `🚀 **执行流程**: 工作流将按照以上顺序执行，对${satelliteCount}颗卫星进行综合分析。`;
            return message;
        };


        // 添加AI工作流生成对话框方法
        const openAutoWorkflowDialog = () => {
            if (selectedSatellites.value.length === 0) {  // 改为检查数组长度
                setExecutionStatus('error', '请先选择卫星');
                return;
            }

            const userInput = prompt(`请描述您对 ${getSelectedSatelliteNames()} 的分析需求：`,
                "例如：进行故障诊断、性能评估、趋势分析等");

            if (userInput) {
                generateAutoWorkflow(userInput);
            }
        };

        // 添加简单的手动布局优化方法
        const simpleLayoutOptimization = () => {
            if (nodes.value.length === 0) return;

            const HORIZONTAL_SPACING = 400;
            const VERTICAL_SPACING = 150;
            const START_X = 150;
            const START_Y = 100;

            // 按节点类型分组
            const dataNodes = nodes.value.filter(n => n.type.includes('data'));
            const analysisNodes = nodes.value.filter(n => !n.type.includes('data') && !n.type.includes('report'));
            const reportNodes = nodes.value.filter(n => n.type.includes('report'));

            // 布局数据节点（左侧）
            dataNodes.forEach((node, index) => {
                node.x = START_X;
                node.y = START_Y + index * VERTICAL_SPACING;
            });

            // 布局分析节点（中间）
            analysisNodes.forEach((node, index) => {
                node.x = START_X + HORIZONTAL_SPACING;
                node.y = START_Y + index * VERTICAL_SPACING;
            });

            // 布局报告节点（右侧）
            reportNodes.forEach((node, index) => {
                node.x = START_X + 2 * HORIZONTAL_SPACING;
                node.y = START_Y + index * VERTICAL_SPACING;
            });

            setExecutionStatus('success', '布局优化完成');
        };

        // 添加清空画布方法
        const clearWorkflowCanvas = () => {
            // 确认对话框，防止误操作
            const userConfirmed = confirm('确定要清空画布吗？这将删除所有节点和连接。');

            if (!userConfirmed) {
                return;
            }

            // 清空节点数组
            nodes.value = [];

            // 清空连接数组
            connections.value = [];

            // 清空工作流名称
            workflowName.value = '';

            // 重置选中的节点
            selectedNode.value = null;

            // 重置连接状态
            connecting.value = false;
            connectionSource.value = null;

            // 显示成功消息
            setExecutionStatus('success', '画布已清空');

            // 在聊天区域添加系统消息
            addSystemMessage('工作流画布已清空，可以重新开始设计工作流。');
        };

        // 注册卫星编辑器组件
        const satelliteEditorRef = ref(null);

        // 卫星编辑相关事件处理
        const handleSatelliteSaved = async (satelliteData) => {
            try {
                // 先立即更新本地列表以提供即时反馈
                if (satelliteData.originalId) {
                    // 编辑现有卫星
                    const list = satelliteData.id.startsWith('GEO') ? geoSatellites.value : leoSatellites.value;
                    const index = list.findIndex(s => s.id === satelliteData.originalId);
                    if (index !== -1) {
                        list[index] = satelliteData;
                    }
                } else {
                    // 添加新卫星
                    const list = satelliteData.type === 'GEO' ? geoSatellites.value : leoSatellites.value;
                    list.push(satelliteData);
                }
                
                // 然后从服务器重新获取完整列表以确保数据一致性
                await fetchSatellites();
                setExecutionStatus('success', '卫星数据已保存并刷新');
                
            } catch (error) {
                console.error('保存后刷新卫星列表失败:', error);
                setExecutionStatus('warning', '卫星已保存，但刷新列表时遇到问题');
            }
        };


        const handleSatelliteDeleted = (satellite) => {
            // 从相应列表中删除卫星
            const list = satellite.id.startsWith('GEO') ? geoSatellites.value : leoSatellites.value;
            const index = list.findIndex(s => s.id === satellite.id);
            if (index !== -1) {
                list.splice(index, 1);
            }
        };

        const nodeEditorRef = ref(null);

        const getNodesByCategory = (category) => {
            return Object.entries(nodeTypes.value)
                .filter(([type, config]) => config.category === category)
                .map(([type, config]) => ({
                    type,
                    ...config
                }));
        };

        const editNodeType = (node) => {
            if (nodeEditorRef.value) {
                nodeEditorRef.value.editNodeType(node);
            }
        };

        const debugNodeType = (node) => {
            if (nodeEditorRef.value) {
                nodeEditorRef.value.selectNodeForDebug(node);
            }
        };

        const openNodeContextMenu = (event, node) => {
            // 可以在这里实现右键菜单
            console.log('右键点击节点:', node);
        };

        // ========== 节点输出查看弹窗 ==========
        const nodeOutputModal = reactive({
            visible: false,
            loading: false,
            nodeId: null,
            nodeTitle: '',
            tab: 'data',        // data | status
            result: null,
            status: null,
            error: null
        });

        const openNodeOutput = async (node) => {
            if (!currentTaskId.value) {
                setExecutionStatus('info', '请先运行工作流');
                return;
            }
            Object.assign(nodeOutputModal, {
                visible: true, loading: true,
                nodeId: node.id, nodeTitle: node.title || node.id,
                tab: 'data', result: null, status: null, error: null
            });
            try {
                const r = await axios.get(`/api/workflow/node-result/${currentTaskId.value}/${node.id}`);
                if (r.data.status === 'success') {
                    nodeOutputModal.result = r.data.node_result.result;
                    nodeOutputModal.status = r.data.node_result.execute_status;
                } else {
                    nodeOutputModal.error = r.data.message || '获取节点输出失败';
                }
            } catch (e) {
                nodeOutputModal.error = '获取节点输出失败: ' + (e.response ? e.response.status : e.message);
            } finally {
                nodeOutputModal.loading = false;
            }
        };

        const closeNodeOutput = () => {
            nodeOutputModal.visible = false;
        };

        const formatNodeResult = (result) => {
            try {
                return JSON.stringify(result, null, 2);
            } catch (_) {
                return String(result);
            }
        };

        // 工作流导入导出相关数据
        const workflowHistoryList = ref([]);
        const showWorkflowHistory = ref(false);

        // 导出工作流到服务器
        const exportWorkflowToServer = async () => {
            if (nodes.value.length === 0) {
                setExecutionStatus('error', '画布中没有工作流可导出');
                return;
            }

            if (!workflowName.value.trim()) {
                setExecutionStatus('error', '请输入工作流名称');
                return;
            }

            try {
                const workflowData = {
                    name: workflowName.value,
                    satellite_ids: getSelectedSatelliteIds(),
                    nodes: nodes.value.map(node => ({
                        id: node.id,
                        type: node.type,
                        x: node.x,
                        y: node.y,
                        title: node.title,
                        description: node.description
                    })),
                    connections: connections.value.map(conn => ({
                        id: conn.id,
                        source: conn.source,
                        target: conn.target,
                        type: conn.type,
                        active: false
                    }))
                };

                setExecutionStatus('info', '正在导出工作流到服务器...');

                const response = await axios.post('/api/workflow/export', {
                    workflow_data: workflowData,
                    filename: workflowName.value.replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '_')
                });

                if (response.data.status === 'success') {
                    setExecutionStatus('success', `工作流已导出到: ${response.data.file_path}`);
                    addSystemMessage(`工作流 "${workflowName.value}" 已导出到服务器`);
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('导出工作流失败:', error);
                setExecutionStatus('error', '导出工作流失败');
            }
        };

        // 从服务器导入工作流
        const importWorkflowFromServer = async () => {
            try {
                setExecutionStatus('info', '正在加载历史工作流列表...');

                const response = await axios.get('/api/workflow/history');

                if (response.data.status === 'success') {
                    workflowHistoryList.value = response.data.workflows;
                    showWorkflowHistory.value = true;
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('加载历史工作流失败:', error);
                setExecutionStatus('error', '加载历史工作流失败');
            }
        };

        // 从服务器加载特定工作流
        const loadWorkflowFromServer = async (filename) => {
            try {
                setExecutionStatus('info', '正在导入工作流...');

                const response = await axios.get(`/api/workflow/history/${filename}`);

                if (response.data.status === 'success') {
                    loadWorkflowData(response.data.workflow);
                    showWorkflowHistory.value = false;
                    setExecutionStatus('success', '工作流导入成功');
                    addSystemMessage(`已导入工作流: ${response.data.workflow.name}`);
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('导入工作流失败:', error);
                setExecutionStatus('error', '导入工作流失败');
            }
        };

        // 加载工作流数据到画布
        const loadWorkflowData = (workflowData) => {
            // 确认是否清空当前工作流
            if (nodes.value.length > 0) {
                const confirmed = confirm('导入工作流将清空当前画布，是否继续？');
                if (!confirmed) return;
            }

            try {
                // 清空当前画布
                nodes.value = [];
                connections.value = [];

                // 设置工作流名称
                workflowName.value = workflowData.name || '导入的工作流';

                // 设置选中的卫星
                if (workflowData.satellite_ids && workflowData.satellite_ids.length > 0) {
                    selectedSatellites.value = [];
                    const allSatellites = [...geoSatellites.value, ...leoSatellites.value];
                    workflowData.satellite_ids.forEach(satelliteId => {
                        const satellite = allSatellites.find(s => s.id === satelliteId);
                        if (satellite) {
                            selectedSatellites.value.push(satellite);
                        }
                    });
                }

                // 添加节点
                if (workflowData.nodes && Array.isArray(workflowData.nodes)) {
                    workflowData.nodes.forEach(nodeData => {
                        addNode(
                            nodeData.type,
                            nodeData.x,
                            nodeData.y,
                            nodeData.id,
                            nodeData.title,
                            nodeData.description
                        );
                    });
                }

                // 添加连接
                if (workflowData.connections && Array.isArray(workflowData.connections)) {
                    connections.value = workflowData.connections.map(conn => ({
                        ...conn,
                        active: false
                    }));
                }

            } catch (error) {
                console.error('加载工作流数据失败:', error);
                throw error;
            }
        };

        // 关闭历史工作流列表
        const closeWorkflowHistory = () => {
            showWorkflowHistory.value = false;
        };

        // 删除服务器上的工作流文件
        const deleteWorkflowFromServer = async (filename) => {
            if (!confirm('确定要删除这个工作流文件吗？')) {
                return;
            }

            try {
                const response = await axios.delete(`/api/workflow/history/${filename}`);

                if (response.data.status === 'success') {
                    // 从列表中移除
                    workflowHistoryList.value = workflowHistoryList.value.filter(
                        workflow => workflow.filename !== filename
                    );
                    setExecutionStatus('success', '工作流文件已删除');
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('删除工作流文件失败:', error);
                setExecutionStatus('error', '删除工作流文件失败');
            }
        };

        // 格式化文件大小
        const formatFileSize = (bytes) => {
            if (bytes === 0) return '0 B';
            const k = 1024;
            const sizes = ['B', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
        };

        // 格式化文件时间
        const formatFileTime = (timestamp) => {
            if (!timestamp) return '';
            
            try {
                const date = typeof timestamp === 'string' ? new Date(timestamp) : new Date(timestamp * 1000);
                return date.toLocaleDateString('zh-CN');
            } catch (e) {
                return '';
            }
        };

        // 显示知识库管理界面
        const showKnowledgeBase = async () => {
            showKnowledgeBaseManager.value = true;
            await fetchKnowledgeBase();
        };

        // 获取知识库列表
        const fetchKnowledgeBase = async () => {
            try {
                knowledgeBaseLoading.value = true;
                const response = await axios.get('/api/knowledge-base/list');
                
                if (response.data.status === 'success') {
                    knowledgeBaseList.value = response.data.workflows;
                    addSystemMessage(`已加载 ${knowledgeBaseList.value.length} 个知识库条目`);
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('获取知识库列表失败:', error);
                setExecutionStatus('error', '获取知识库列表失败');
            } finally {
                knowledgeBaseLoading.value = false;
            }
        };

        // 查看知识库条目详情
        const viewKnowledgeDetails = async (item) => {
            try {
                const response = await axios.get(`/api/knowledge-base/details/${item._id}`);
                
                if (response.data.status === 'success') {
                    knowledgeBaseDetails.value = response.data.workflow;
                    selectedKnowledgeItem.value = item;
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('获取知识库详情失败:', error);
                setExecutionStatus('error', '获取知识库详情失败');
            }
        };

        // 删除知识库条目
        const deleteKnowledgeItem = async (item) => {
            if (!confirm(`确定要删除知识库条目 "${item.title}" 吗？此操作不可恢复。`)) {
                return;
            }
            
            try {
                const response = await axios.delete(`/api/knowledge-base/delete/${item._id}`);
                
                if (response.data.status === 'success') {
                    setExecutionStatus('success', `已删除: ${item.title}`);
                    knowledgeBaseList.value = knowledgeBaseList.value.filter(k => k._id !== item._id);
                    addSystemMessage(`已从知识库删除: ${item.title}`);
                    
                    // 如果当前查看的是被删除的条目，清除详情
                    if (selectedKnowledgeItem.value && selectedKnowledgeItem.value._id === item._id) {
                        knowledgeBaseDetails.value = null;
                        selectedKnowledgeItem.value = null;
                    }
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('删除知识库条目失败:', error);
                setExecutionStatus('error', '删除知识库条目失败');
            }
        };

        // 从知识库加载工作流到画布
        const loadWorkflowFromKnowledgeBase = async (item) => {
            if (!confirm(`将加载工作流 "${item.title}" 到画布。当前画布内容将被替换，是否继续？`)) {
                return;
            }
            
            try {
                const response = await axios.get(`/api/knowledge-base/load/${item._id}`);
                
                if (response.data.status === 'success') {
                    loadWorkflowData(response.data.workflow_data);
                    showKnowledgeBaseManager.value = false;
                    setExecutionStatus('success', `已加载工作流: ${item.title}`);
                    addSystemMessage(`已从知识库加载工作流: ${item.title}`);
                } else {
                    setExecutionStatus('error', response.data.message);
                }
            } catch (error) {
                console.error('从知识库加载工作流失败:', error);
                setExecutionStatus('error', '从知识库加载工作流失败');
            }
        };

        // 筛选知识库列表
        const filteredKnowledgeBase = computed(() => {
            let filtered = knowledgeBaseList.value;
            
            // 搜索筛选
            if (knowledgeBaseSearch.value) {
                const searchTerm = knowledgeBaseSearch.value.toLowerCase();
                filtered = filtered.filter(item => 
                    item.title.toLowerCase().includes(searchTerm) ||
                    item.description.toLowerCase().includes(searchTerm) ||
                    item.tags.toLowerCase().includes(searchTerm) ||
                    item.satellite_types.toLowerCase().includes(searchTerm)
                );
            }
            
            // 类型筛选
            if (knowledgeBaseFilter.value !== 'all') {
                filtered = filtered.filter(item => 
                    item.satellite_types.toLowerCase().includes(knowledgeBaseFilter.value.toLowerCase())
                );
            }
            
            return filtered;
        });

        // 格式化日期显示
        const formatKnowledgeDate = (dateString) => {
            const date = new Date(dateString);
            return date.toLocaleDateString('zh-CN') + ' ' + date.toLocaleTimeString('zh-CN', { 
                hour: '2-digit', 
                minute: '2-digit' 
            });
        };

        // 关闭知识库管理界面
        const closeKnowledgeBaseManager = () => {
            showKnowledgeBaseManager.value = false;
            knowledgeBaseList.value = [];
            knowledgeBaseDetails.value = null;
            selectedKnowledgeItem.value = null;
            knowledgeBaseSearch.value = '';
            knowledgeBaseFilter.value = 'all';
        };




        return {
            // 工作流执行 / 节点输出查看（阶段 2.2）
            currentTaskId,
            nodeOutputModal,
            openNodeOutput,
            closeNodeOutput,
            formatNodeResult,
            geoSatellites,
            leoSatellites,
            workflowName,
            nodes,
            connections,
            selectedNode,
            selectedNodeSchema,
            closeNodeConfig,
            resetNodeParameters,
            connecting,
            connectionSource,
            selectedSatellites,
            selectSatellite,
            executionStatus,
            executionResult,
            showResults,
            isSatelliteSelected,
            getSelectedSatelliteNames,
            getSelectedSatelliteIds,
            // 数据文件选择相关方法
            selectedDataFiles,
            isDataFileSelected,
            selectDataFile,
            toggleSatelliteExpansion,
            updateSelectedSatellitesFromDataFiles,
            getSelectedDataFileIds,
            // 大模型对话相关属性
            addThinkingMessage,
            chatCollapsed,
            chatMessages,
            userInput,
            isAssistantTyping,
            getNodeTitle,
            getNodeName,
            getNodeDescription,
            dragStart,
            onDrop,
            addNode,
            removeNode,
            selectNode,
            startConnection,
            startDrag,
            getConnectionStyle,
            getArrowStyle,
            saveWorkflow,
            runWorkflow,
            showHelp,
            showSettings,
            showUserPanel,
            showReport,
            reportLoading,
            reportError,
            reportTitle,
            reportTime,
            reportSections,
            comprehensiveConclusion,
            activeTab,
            calculateOverallScore,
            generateKeyRecommendations,
            closeReport,
            downloadReport,
            getTabTitle,
            getStatusClass,
            formatReportContent,
            formatChatMarkdown,
            handleKeydown,
            connectionStatus,
            getConnectionStatusText,
            // 大模型对话相关方法
            toggleChat,
            clearChat,
            sendMessage,
            toggleThinking,
            formatTime,
            openAutoWorkflowDialog,
            showAutoWorkflowPanel,
            autoWorkflowLoading,
            autoWorkflowResult,
            generateWorkflowDescription,
            createConnectionsByType,
            createParallelBranches,
            connectAnalysesToReports,
            // 分支新增方法
            onOutputPortClick,
            onInputPortClick,
            calculateSequentialPath,
            getConnectionClass,
            getConnectionKey,
            getInputConnectionCount,
            getOutputConnectionCount,
            getNodeStatusClass,
            getStatusIcon,
            getStatusText,
            calculateConnectionPath,
            activateConnection,
            deactivateConnection,
            getNodeConnections,
            simpleLayoutOptimization,
            clearWorkflowCanvas,
            //卫星编辑子界面
            satelliteEditorRef,
            handleSatelliteSaved,
            handleSatelliteDeleted,
            //节点编辑器
            addNodeType,
            updateNodeType,
            deleteNodeType,
            nodeEditorRef,
            getNodesByCategory,
            editNodeType,
            debugNodeType,
            openNodeContextMenu,
            //工作流导入导出相关
            workflowHistoryList,
            showWorkflowHistory,
            exportWorkflowToServer,
            importWorkflowFromServer,
            loadWorkflowFromServer,
            loadWorkflowData,
            closeWorkflowHistory,
            deleteWorkflowFromServer,
            formatFileSize,
            formatFileTime,
            saveWorkflowWithConfirmation,
            showKnowledgeBaseDialog,
            knowledgeBaseForm,
            isSavingToKnowledgeBase,
            saveToKnowledgeBase,
            closeKnowledgeBaseDialog,
                // 知识库查看和管理相关
            showKnowledgeBaseManager,
            knowledgeBaseList,
            knowledgeBaseLoading,
            knowledgeBaseSearch,
            knowledgeBaseFilter,
            selectedKnowledgeItem,
            knowledgeBaseDetails,
            filteredKnowledgeBase, // 这是计算属性
            showKnowledgeBase,
            fetchKnowledgeBase,
            viewKnowledgeDetails,
            deleteKnowledgeItem,
            loadWorkflowFromKnowledgeBase,
            formatKnowledgeDate,
            closeKnowledgeBaseManager,
                // 对话框大小调整相关属性
            chatPanelHeight,
            isResizing,
            startResize,
            chatBody,

        };
    },

    components: {
        'satellite-editor': SatelliteEditor,
        'node-editor': NodeEditor
    }


}).mount('#app');
