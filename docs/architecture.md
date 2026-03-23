# 架构说明

## 1. 系统概览

本项目采用前后端分离 + 多中间件协同 + LangGraph 编排的企业知识中台架构，核心组成如下：

- 前端工作台：`React + Ant Design`
- API 服务：`FastAPI`
- Agent 编排层：`LangGraph`
- 运行时配置层：`RuntimeConfigService + runtime_settings.json`
- LLM 能力层：`LangChain + OpenAI Compatible API + Qwen / Ollama`
- 检索层：`Milvus + BM25 + Rerank`
- 存储层：`MySQL + Redis + JSON fallback`
- 文档处理层：`PyMuPDF + pdfplumber + unstructured`
- 部署层：`Docker Compose + Nginx + Prometheus`

## 2. 分层架构

### 表现层

- 智能问答工作台
- 知识库管理
- 文档预览与片段查看
- Agent Trace Studio
- Ops Cockpit 可视化大屏

### 服务层

- 问答接口
- 运行时配置接口
- 文档上传与重建索引接口
- 文档重切分接口
- 检索实验接口
- 会话接口
- 策略反馈接口

### 编排层

- `Supervisor`
- `Understand`
- `Planning`
- `Decompose`
- `Retrieve`
- `Evidence Review`
- `Query Rewrite`
- `Rerank`
- `Answer`
- `Critique`
- `Validate`
- `Follow-up`

### 数据层

- `MySQL`
  - 文档、分块、会话
- `Redis`
  - 问答缓存、会话加速
- `Milvus`
  - 向量集合、相似度搜索

## 3. 12-Agent 关系图

```mermaid
flowchart LR
    U[User Question] --> S[Supervisor Agent]
    S --> U1[Understand Agent]
    U1 --> P[Planning Agent]
    P --> D{Need Decomposition?}
    D -->|Yes| DC[Decompose Agent]
    D -->|No| R[Retrieve Agent]
    DC --> R
    R --> ER[Evidence Review Agent]
    ER -->|Insufficient Evidence| QR[Query Rewrite Agent]
    QR --> R
    ER -->|Enough Evidence| RR[Rerank Agent]
    RR --> A[Answer Agent]
    A --> C[Critique Agent]
    C -->|Revise Answer| A
    C -->|Need More Evidence| QR
    C -->|Approved| V[Validate Agent]
    V --> F[Follow-up Agent]
    F --> O[Answer + Citations + Trace]
```

上图体现了两个显式闭环：

- 检索反思闭环：`Retrieve -> Evidence Review -> Query Rewrite -> Retrieve`
- 生成修订闭环：`Answer -> Critique -> Answer`，必要时还可通过 `Critique -> Query Rewrite` 回到检索闭环

## 4. Agent 职责划分

| Agent | 作用 | 输入 | 输出 |
| --- | --- | --- | --- |
| `supervisor_agent` | 读取问题、上下文和反馈偏好，决定本轮总策略 | question, history, feedback | route_hint, search_mode |
| `understand_agent` | 理解问题类型与检索意图 | question, history | route, retrieval_query |
| `planning_agent` | 生成执行计划与成功标准 | question, route | plan_steps, success_criteria |
| `decompose_agent` | 拆分复杂问题 | question, route | decomposition |
| `retrieve_agent` | 执行混合检索 | queries, scope | retrieved chunks |
| `evidence_review_agent` | 判断当前证据是否充分 | question, retrieved | sufficient, missing_aspects |
| `query_rewrite_agent` | 改写查询并发起下一轮召回 | question, gaps | rewritten queries |
| `rerank_agent` | 对召回片段进行精排 | question, retrieved | reranked chunks |
| `answer_agent` | 基于证据和计划生成答案 | question, plan, evidence | answer |
| `critique_agent` | 审核答案质量并驱动再次生成或补检索 | question, answer, evidence | critique_action |
| `validate_agent` | 产出最终置信度与风险提示 | question, answer | confidence, warning |
| `follow_up_agent` | 给出推荐追问 | answer, citations | follow_up_questions |

## 5. RL 风格反馈图

当前项目接入的是在线反馈强化策略，不是训练级 PPO / RLHF。系统通过用户评分和反馈样本累积奖励统计，供 `Supervisor Agent` 后续路由决策参考。

```mermaid
flowchart LR
    Q[User Question] --> WF[LangGraph Workflow]
    WF --> ANS[Answer + Route + Trace]
    ANS --> FB[User Feedback Score]
    FB --> FS[Feedback Store]
    FS --> PS[Route Preference Summary]
    PS --> S[Supervisor Agent]
    S --> WF
```

该机制的目标是：

- 提高高评分路由在相似问题上的优先级
- 累积不同问题类型的经验偏好
- 在不做离线训练的前提下实现在线策略优化

## 6. 检索架构

当前检索策略为混合检索：

- 语义召回：`Embedding + Milvus`
- 关键词召回：`BM25 / keyword_score`
- 精排：`Rerank`

检索参数支持运行时配置：

- `RETRIEVAL_CANDIDATE_MULTIPLIER`
- `RETRIEVAL_VECTOR_WEIGHT`
- `RETRIEVAL_KEYWORD_WEIGHT`
- `MILVUS_METRIC_TYPE`
- `EMBEDDING_DIMENSIONS / EMBEDDING_BATCH_SIZE / EMBEDDING_NORMALIZE`

### 检索链路图

```mermaid
flowchart LR
    Q[Question] --> E[Embedding Query]
    Q --> B[BM25 Query]
    E --> M[Milvus Recall]
    B --> K[Keyword Recall]
    M --> MERGE[Candidate Merge]
    K --> MERGE
    MERGE --> RERANK[Rerank]
    RERANK --> CTX[Final Context]
    CTX --> A[Answer Agent]
```

## 7. 多模态文档处理

支持输入：

- Markdown
- PDF
- TXT
- CSV
- 图片
- 扫描件

处理方式：

- 文本文件直接解析
- PDF 使用 `PyMuPDF / pdfplumber`
- 图片与扫描件走视觉模型回退链路
- 解析结果统一进入分块、嵌入和索引流程

## 8. 存储设计

### MySQL

主要表：

- `knowledge_documents`
- `knowledge_chunks`
- `chat_sessions`

### Redis

主要用途：

- 问答缓存
- 会话缓存
- 高频问题与热点结果复用

### Milvus

主要用途：

- 知识分块向量存储
- 相似度搜索
- 向量集合自动恢复与重建

## 9. 可用性设计

- 外部依赖不可用时自动回退到本地 JSON / 内存模式
- 模型切换时支持 `Embedding` 重建
- Milvus 维度异常时支持自动识别与恢复
- 前端增加接口类型校验，避免 HTML 被当成 JSON
- 知识库为空、后端重启中等场景均提供显式状态页

## 10. 监控与运维

当前部署层支持：

- `Docker Compose`
- `Nginx` 网关
- `Prometheus` 监控

可继续扩展：

- Grafana 仪表板
- Trace 链路追踪
- 告警通知

## 11. 运行时配置与热重载

- 配置来源优先级：`runtime_settings.json` > `.env` 默认值
- 更新入口：`GET/PUT /api/v1/system/runtime-config`
- 更新行为：刷新配置缓存并重新初始化核心服务（知识库、检索器、会话服务、工作流）

优点：

- 不改镜像即可在线调参
- 可快速验证分块参数、路由与检索权重
- 在演示场景下显著降低运维成本

## 12. 实时执行进度机制

问答流程在服务端写入“运行中助手消息”，并在工作流各节点持续更新 metadata：

- `status=running` 时前端轮询会话详情
- `agent_trace` 逐步增长
- 回答完成后自动 `finalize_pending_assistant`

该机制用于提升可观测性，降低用户等待期间的空白感。
