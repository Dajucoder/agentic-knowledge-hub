# 架构说明

## 1. 系统概览

本项目采用前后端分离 + 多中间件协同的架构，整体由以下部分组成：

- 前端工作台：`React + Ant Design`
- API 服务：`FastAPI`
- Agent 编排层：`LangGraph`
- LLM 能力层：`LangChain + OpenAI Compatible API + Qwen / Ollama`
- 检索层：`Milvus + BM25 + Rerank`
- 存储层：`MySQL + Redis + JSON fallback`
- 文档处理层：`PyMuPDF + pdfplumber + unstructured`
- 部署层：`Docker Compose + Nginx + Prometheus`

## 2. 逻辑分层

### 表现层

- 问答交互
- 知识库管理
- 会话管理
- Agent Trace 展示
- 策略反馈展示

### 服务层

- 问答接口
- 文档上传接口
- 检索接口
- 会话接口
- 反馈接口

### 编排层

- `Supervisor`
- `Understand`
- `Decompose`
- `Retrieve`
- `Rerank`
- `Answer`
- `Validate`
- `Follow-up`

### 数据层

- `MySQL`
  - 文档、分块、会话
- `Redis`
  - 缓存、会话加速
- `Milvus`
  - 向量集合、相似度搜索

## 3. 多 Agent 工作流

### 3.1 Supervisor

职责：

- 读取问题、历史上下文和策略偏好
- 规划本次执行路径
- 决定是否拆解复杂问题

### 3.2 Understand

职责：

- 识别问题类型
- 提取关键词
- 判断是检索、总结、对比还是流程类问题

### 3.3 Decompose

职责：

- 将复杂问题拆成多个子问题
- 支持多跳问答或组合型问题

### 3.4 Retrieve

职责：

- 执行向量检索
- 执行关键词召回
- 结合权限域和文档范围过滤

### 3.5 Rerank

职责：

- 对召回候选片段精排
- 提升上下文相关性

### 3.6 Answer

职责：

- 严格基于检索结果生成回答
- 输出引用来源和文档片段

### 3.7 Validate

职责：

- 校验回答与证据的一致性
- 输出置信度与风险提示

### 3.8 Follow-up

职责：

- 给出推荐追问
- 提升多轮交互体验

## 4. 检索架构

当前检索策略为混合检索：

- 语义召回：`Embedding + Milvus`
- 关键词召回：`BM25 / keyword_score`
- 精排：`Rerank`

### 检索目标

- 提高制度条款类问题命中率
- 提高编号、专有名词、关键词问题召回率
- 提高复杂语义问题的相关性

## 5. 多模态文档处理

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

## 6. 存储设计

### MySQL

主要表：

- `knowledge_documents`
- `knowledge_chunks`
- `chat_sessions`

### Redis

主要用途：

- 问答缓存
- 会话缓存

### Milvus

主要用途：

- 知识分块向量存储
- 相似度搜索
- 向量集合自动恢复与重建

## 7. 可用性设计

- 外部依赖不可用时自动回退到本地 JSON / 内存模式
- 模型切换时支持 Embedding 重建
- Milvus 维度异常时支持自动识别与恢复
- 前端增加接口类型校验，避免 HTML 被当成 JSON

## 8. 监控与运维

当前部署层支持：

- `Docker Compose`
- `Nginx` 网关
- `Prometheus` 监控

可进一步扩展：

- Grafana 仪表板
- Trace 链路追踪
- 告警通知
