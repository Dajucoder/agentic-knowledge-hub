# 开发说明

本文档面向项目开发者，说明本项目的本地开发、调试、联调、排障和迭代方式。

## 1. 项目目标

本项目聚焦企业内部知识中台场景，面向制度文档、产品资料、运营周报、图文说明、扫描件等异构资料，构建一套支持：

- 多模态知识接入
- 混合检索增强生成
- 多智能体协同问答
- 多轮会话与缓存优化
- 来源溯源与权限隔离
- 容器化部署与监控

的完整企业级智能问答系统。

## 2. 开发环境建议

推荐环境：

- `Python 3.11` 或 `Python 3.12`
- `Node.js 20+`
- `Docker` / `Docker Compose`
- `Git`

不建议直接使用：

- `Python 3.14`
  - `LangChain / LangGraph` 可能出现依赖兼容 warning

## 3. 目录说明

### 后端

- `backend/app/api`
  - FastAPI 路由与接口定义
- `backend/app/agents`
  - 多 Agent 编排入口和工作流状态管理
- `backend/app/services`
  - 文档解析、检索、缓存、会话、向量库、模型调用等核心服务
- `backend/app/repositories`
  - `MySQL / JSON` 仓储实现
- `backend/app/schemas`
  - 请求响应模型定义
- `backend/app/utils`
  - 文本分块、Embedding fallback、相似度计算等工具
- `backend/tests`
  - 核心流程测试

### 前端

- `frontend/src/App.jsx`
  - 工作台主界面
- `frontend/src/api.js`
  - 前后端接口封装
- `frontend/src/styles.css`
  - 视觉样式

### 部署

- `docker-compose.yml`
  - 整体编排
- `deploy/nginx`
  - 前端静态服务与网关配置
- `deploy/prometheus`
  - Prometheus 监控配置

## 4. 后端设计

### 4.1 核心服务

- `document_parser.py`
  - 统一解析 `PDF / TXT / CSV / Markdown / 图片`
- `knowledge_base.py`
  - 文档入库、分块、向量生成、文档管理、重建索引
- `retrieval.py`
  - `Embedding + BM25` 混合检索
- `llm.py`
  - 基于 OpenAI 兼容协议接入 Qwen / Ollama，并融合 LangChain Runnable
- `session_store.py`
  - 多轮会话持久化与回退策略
- `cache.py`
  - 问答缓存
- `milvus_store.py`
  - Milvus 向量集合维护与兼容性恢复
- `feedback_store.py`
  - 反馈统计与 Supervisor 路由偏好参考

### 4.2 工作流

当前工作流节点：

1. `supervisor`
2. `understand`
3. `plan`
4. `decompose`
5. `retrieve`
6. `reflect_retrieval`
7. `rewrite_query`
8. `rerank`
9. `answer`
10. `critique`
11. `validate`
12. `follow_up`

对应 Agent：

- `supervisor_agent`
- `understand_agent`
- `planning_agent`
- `decompose_agent`
- `retrieve_agent`
- `evidence_review_agent`
- `query_rewrite_agent`
- `rerank_agent`
- `answer_agent`
- `critique_agent`
- `validate_agent`
- `follow_up_agent`

当前采用双闭环范式：

- 检索反思闭环：`retrieve -> reflect_retrieval -> rewrite_query -> retrieve`
- 生成修订闭环：`answer -> critique -> answer`，必要时 `critique -> rewrite_query`

### 4.3 路由策略

系统会根据问题类型动态选择不同执行路径：

- `retrieval`
  - 事实查找类
- `summary`
  - 摘要总结类
- `comparison`
  - 对比分析类
- `workflow`
  - 流程步骤类

## 5. 前端设计

当前前端为 `React + Ant Design` 企业工作台，主要包含：

- 系统概览区
- 知识库管理区
- 文档上传与样例导入
- 问答主面板
- 回答溯源区
- Agent Trace 区
- 检索实验台
- 策略反馈面板
- 多 Agent 拓扑展示
- Agent 流程泳道图
- 检索召回漏斗
- 会话活跃趋势图

## 6. 环境变量说明

### 6.1 基础配置

```env
APP_NAME=agentic-knowledge-hub
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000
```

### 6.2 模型配置

```env
LLM_PROVIDER=ollama
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=qwen3:1.7b
VISION_MODEL=qwen2.5vl:3b
EMBEDDING_MODEL=qwen3-embedding:0.6b
EMBEDDING_DIMENSIONS=0
EMBEDDING_BATCH_SIZE=16
EMBEDDING_NORMALIZE=true
EMBEDDING_ENCODING_FORMAT=float
LLM_TIMEOUT_SECONDS=30.0
```

### 6.3 中间件配置

```env
USE_MILVUS=true
MILVUS_URI=http://127.0.0.1:19531
MILVUS_COLLECTION=enterprise_knowledge
MILVUS_METRIC_TYPE=IP

USE_MYSQL=true
MYSQL_DSN=mysql+pymysql://root:root@127.0.0.1:3307/knowledge_hub

USE_REDIS=true
REDIS_URL=redis://127.0.0.1:6380/0
```

### 6.4 业务配置

```env
DEFAULT_PERMISSION_SCOPE=public
MAX_HISTORY_MESSAGES=12
TOP_K=6
RETRIEVAL_CANDIDATE_MULTIPLIER=4
RETRIEVAL_VECTOR_WEIGHT=0.7
RETRIEVAL_KEYWORD_WEIGHT=0.3
CHUNK_SIZE=500
CHUNK_OVERLAP=80
ANSWER_TEMPERATURE=0.2
CACHE_TTL_SECONDS=600
DATA_DIR=./data
```

### 6.5 Embedding 调参建议

- `EMBEDDING_MODEL`
  - 切换 embedding 模型
- `EMBEDDING_DIMENSIONS`
  - 在兼容的模型上手动控制向量维度，`0` 表示沿用模型默认值
- `EMBEDDING_BATCH_SIZE`
  - 控制入库和重建索引时的批量大小
- `EMBEDDING_NORMALIZE`
  - 控制向量是否归一化
- `EMBEDDING_ENCODING_FORMAT`
  - 兼容 OpenAI embedding 接口的编码格式参数
- `RETRIEVAL_VECTOR_WEIGHT`
  - 调高时更偏语义召回
- `RETRIEVAL_KEYWORD_WEIGHT`
  - 调高时更偏编号、名词、关键词命中
- `RETRIEVAL_CANDIDATE_MULTIPLIER`
  - 调高时初始候选更多，召回更稳，但会增加后续重排成本
- `MILVUS_METRIC_TYPE`
  - 推荐和 `EMBEDDING_NORMALIZE` 联动调整：
  - 归一化向量常见搭配 `IP / COSINE`
  - 未归一化向量可按模型特性评估 `L2`

## 7. 启动方式

### 7.1 仅后端本地启动

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 7.2 仅前端本地启动

```bash
cd frontend
npm install
npm run dev
```

### 7.3 完整 Docker 启动

```bash
cp .env.example .env
docker compose up -d --build
```

### 7.4 启动后访问

- 前端：`http://localhost:5173`
- 后端 Swagger：`http://localhost:8000/docs`
- 网关：`http://localhost`
- Prometheus：`http://localhost:9090`

## 8. 发布策略

当前仓库采用手动发布策略：

- 允许手动创建 `tag`
- 允许手动创建 GitHub `release`
- 不配置自动发版工作流
- 只有在明确提出“现在发版”时才执行发布动作

## 9. 本地 Ollama 使用方式

推荐拉取：

```bash
ollama pull qwen3:1.7b
ollama pull qwen3-embedding:0.6b
ollama pull qwen2.5vl:3b
```

如果使用 Docker Compose 中的 `ollama` 服务，也可以在容器内执行：

```bash
docker compose exec ollama ollama pull qwen3:1.7b
docker compose exec ollama ollama pull qwen3-embedding:0.6b
docker compose exec ollama ollama pull qwen2.5vl:3b
```

## 10. 知识库开发说明

### 10.1 文档接入流程

1. 上传文件
2. `DocumentParser` 解析内容块
3. `chunk_text` 执行分块
4. `EmbeddingService` 生成向量
5. 写入 `MySQL`
6. 写入 `Milvus`
7. 刷新前端概览和文档列表

### 10.2 重建索引

适合以下场景：

- 切换 embedding 模型
- 文档解析逻辑调整
- 向量库异常恢复

调用接口：

```bash
POST /api/v1/knowledge/rebuild-embeddings
```

## 10. 调试建议

### 10.1 前端调试

查看前端构建：

```bash
cd frontend
npm run build
```

如果页面请求接口返回 HTML，请先检查：

```bash
curl -i http://localhost:5173/api/v1/health
lsof -nP -iTCP:5173 -sTCP:LISTEN
```

典型原因：

- `/api` 没有被代理到后端
- 另一个项目的 Vite 占用了 `localhost:5173`

### 10.2 后端调试

查看日志：

```bash
docker compose logs backend --tail 200
```

### 10.3 Milvus 调试

查看集合与行数：

```bash
docker compose exec backend python -c "from pymilvus import MilvusClient; client=MilvusClient(uri='http://milvus:19530'); print(client.list_collections()); print(client.get_collection_stats(collection_name='enterprise_knowledge'))"
```

### 10.4 Redis 调试

```bash
docker compose exec redis redis-cli DBSIZE
```

### 10.5 MySQL 调试

```bash
docker compose exec mysql mysql -uroot -proot -D knowledge_hub -e "SHOW TABLES;"
```

## 11. 测试建议

### 11.1 后端测试

```bash
cd backend
pytest
```

### 11.2 前端构建验证

```bash
cd frontend
npm run build
```

### 11.3 完整链路 smoke

建议至少验证：

- 健康检查
- 样例知识导入
- 创建会话
- 发起一次问答
- 再发起一次相同问答验证缓存
- 检查 `MySQL / Redis / Milvus` 是否有数据

## 12. 常见问题

### 12.1 接口返回 HTML 而不是 JSON

检查：

- 是否访问了错误端口
- 是否有旧的本地 Vite 占用 `5173`
- 前端静态 Nginx 是否配置了 `/api` 代理

### 12.2 Milvus 向量维度不匹配

通常发生在切换 embedding 模型之后。处理方式：

1. 调用 `POST /api/v1/knowledge/rebuild-embeddings`
2. 让系统自动重建 Milvus 集合

### 12.3 首次 Ollama 推理较慢

首次推理会有：

- 模型冷启动
- 首次加载权重
- 首次 Embedding 建立连接

属于正常现象。

## 13. 建议迭代方向

- 增加用户登录、租户隔离、文档权限校验
- 增加 OCR、表格结构化、图片框选问答
- 增加批量导入和异步任务队列
- 增加离线评测与 Prompt 版本管理
- 增加知识库版本控制和增量更新机制
