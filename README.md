# 基于多智能体 + 多模态 RAG 的企业知识中台问答系统

面向企业内部制度文档、产品资料、运营报表、图片类说明文档等多源异构数据，构建一套基于 `Qwen + LangChain/LangGraph + Milvus` 的企业知识问答系统。系统融合 `RAG` 检索增强生成、多智能体协同、多模态文档解析、混合检索、可解释溯源与权限隔离能力，支持从文档接入、知识构建、检索问答到前端交互、监控部署的完整工程链路。

> 企业级知识中台 Demo，覆盖文档接入、混合检索、多 Agent 闭环问答、前端工作台、监控部署与 GitHub 版本发布链路。

## 快速导航

- 当前增强版：`v1.1.0`
- 旧版稳定回退：`v1.0.0`
- 旧版维护分支：`release/v1.0.0`
- 后端接口文档：`/docs`
- 运行文档：[docs/development.md](docs/development.md)
- 架构说明：[docs/architecture.md](docs/architecture.md)
- API 说明：[docs/api.md](docs/api.md)
- 版本说明：[docs/releases/v1.1.0.md](docs/releases/v1.1.0.md)

当前仓库版本建议按以下方式理解：

- `v1.0.0`：旧版稳定基线，用于回退与 release 维护
- `v1.1.0`：当前增强版，包含闭环多 Agent、前端懒加载工作台和可视化大屏

## 版本概览

| 版本 | 定位 | 说明 |
| --- | --- | --- |
| `v1.0.0` | 稳定基线 | 首个完整可运行版本，适合作为旧版回退点 |
| `v1.1.0` | 当前增强版 | 新增闭环多 Agent、每轮可视化 Trace、知识库增强管理、懒加载工作台和可视化大屏 |

## 项目亮点

- `多智能体协同`：基于 `LangGraph` 构建 `Supervisor -> Understand -> Planning -> Decompose -> Retrieve -> Evidence Review -> Query Rewrite -> Rerank -> Answer -> Critique -> Validate -> Follow-up` 的闭环工作流。
- `多模态知识处理`：支持 `PDF / 扫描件 / Markdown / 图片 / 表格类文本` 的统一解析与索引，覆盖图文混排和扫描文档场景。
- `混合检索优化`：结合 `Embedding + BM25 + Rerank + Milvus`，同时提升语义召回、关键词召回和最终上下文相关性。
- `可解释问答`：回答附带引用片段、来源文档、执行路由、Agent Trace 与置信提示。
- `工程化落地`：覆盖 `FastAPI + React + Docker + Nginx + Prometheus + MySQL + Redis + Milvus + Ollama` 的完整可运行体系。

## 技术栈

- 后端：`Python`、`FastAPI`、`LangChain`、`LangGraph`
- 大模型：`Qwen`、`OpenAI Compatible API`、`Ollama`
- 检索与存储：`Milvus`、`MySQL`、`Redis`
- 文档处理：`PyMuPDF`、`pdfplumber`、`unstructured`
- 前端：`React`、`Vite`、`Ant Design`
- 部署运维：`Docker`、`Docker Compose`、`Nginx`、`Prometheus`

## 页面与能力总览

- 智能问答工作台：支持多轮会话、上下文追问、答案溯源和反馈打分
- Agent Trace Studio：展示每轮真实执行路径、输入输出、轮次和状态
- Ops Cockpit：展示 Agent 流程泳道图、检索召回漏斗、会话趋势
- Knowledge Library：支持文档状态标签、分块数、索引时间、重建 embeddings、上传进度
- Search Workbench：可单独验证检索效果和召回片段
- Agent Catalog：展示 12 个 Agent 的职责、输入与输出

## 核心能力

- 企业知识文档上传、解析、清洗、分块、嵌入、索引
- 文本、图片、扫描 PDF 的多模态解析与知识入库
- 基于私有知识库的 `RAG` 主链路问答
- `Supervisor Agent` 驱动的多 Agent 协同问答流程
- 检索型、总结型、对比型、流程型问题动态路由
- 多轮会话、上下文追问、指代消解与会话管理
- `Milvus` 向量检索、`BM25` 关键词检索、重排融合
- `MySQL` 文档/分块/会话持久化
- `Redis` 问答缓存与会话加速
- 回答引用、置信度、风险提示、追问建议
- 前端工作台、知识库管理、文档预览、Agent 可视化
- `Prometheus` 监控与 `Nginx` 反向代理

## 当前 Agent 架构

系统当前内置 `12` 个 Agent：

1. `supervisor_agent`
2. `understand_agent`
3. `planning_agent`
4. `decompose_agent`
5. `retrieve_agent`
6. `evidence_review_agent`
7. `query_rewrite_agent`
8. `rerank_agent`
9. `answer_agent`
10. `critique_agent`
11. `validate_agent`
12. `follow_up_agent`

其中 `supervisor_agent` 负责总控路由，`planning_agent` 负责任务规划，`evidence_review_agent + query_rewrite_agent + critique_agent` 共同构成检索反思与答案修订环路。

## 项目结构

```text
.
├── backend
│   ├── app
│   │   ├── agents
│   │   ├── api
│   │   ├── core
│   │   ├── repositories
│   │   ├── schemas
│   │   ├── services
│   │   └── utils
│   ├── requirements.txt
│   └── tests
├── frontend
│   ├── src
│   ├── package.json
│   └── Dockerfile
├── data
│   ├── index
│   ├── samples
│   └── uploads
├── deploy
│   ├── nginx
│   └── prometheus
├── docs
│   ├── api.md
│   ├── architecture.md
│   └── development.md
├── .env.example
├── docker-compose.yml
└── README.md
```

## 架构总览

### 后端链路

1. 用户发起提问
2. `SessionStore` 读取会话上下文
3. `Supervisor Agent` 选择执行策略
4. `Understand Agent` 识别问题类型与意图
5. `Planning Agent` 生成执行计划和成功标准
6. `Decompose Agent` 对复杂问题拆解子任务
7. `Retrieve Agent` 执行 `Milvus + BM25` 混合检索
8. `Evidence Review Agent` 评估证据充分性
9. `Query Rewrite Agent` 在证据不足时改写查询进入下一轮检索
10. `Rerank Agent` 对候选片段重排
11. `Answer Agent` 基于检索上下文生成答案
12. `Critique Agent` 审稿并决定是否继续修订
13. `Validate Agent` 输出置信度与风险提示
14. `Follow-up Agent` 生成推荐追问
15. 前端展示答案、引用、Trace、策略信息

### 数据流

- 文档接入：上传文件 -> 解析/清洗 -> 分块 -> 生成 Embedding -> 写入 `MySQL + Milvus`
- 问答链路：问题 -> 检索 -> 重排 -> 生成 -> 校验 -> 缓存到 `Redis`
- 会话链路：消息历史 -> `Redis / MySQL / 本地回退`
- 反馈链路：用户评分 -> 策略统计 -> `Supervisor Agent` 路由参考

## 运行模式

项目支持两种主要模式：

- `本地轻量模式`
  - 关闭 `MySQL / Redis / Milvus`
  - 回退到本地 JSON / 内存缓存
  - 适合快速开发和单机体验
- `完整联调模式`
  - 启用 `MySQL + Redis + Milvus + Ollama + Nginx + Prometheus`
  - 适合演示、验收和工程化部署验证

## 环境变量

常用配置项如下：

```env
APP_NAME=agentic-knowledge-hub
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000

LLM_PROVIDER=ollama
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=qwen3:1.7b
VISION_MODEL=qwen2.5vl:3b
EMBEDDING_MODEL=qwen3-embedding:0.6b
LLM_TIMEOUT_SECONDS=30.0

USE_MILVUS=true
MILVUS_URI=http://127.0.0.1:19531
MILVUS_COLLECTION=enterprise_knowledge
USE_MYSQL=true
USE_REDIS=true
MYSQL_DSN=mysql+pymysql://root:root@127.0.0.1:3307/knowledge_hub
REDIS_URL=redis://127.0.0.1:6380/0
```

说明：

- 如果接阿里云或其他 OpenAI 兼容服务，只需要替换 `OPENAI_API_KEY / OPENAI_BASE_URL / LLM_MODEL`
- 如果接本地 `Ollama`，`OPENAI_API_KEY` 可以使用占位值，例如 `ollama`
- `VISION_MODEL` 需要替换成实际支持视觉输入的本地模型

## 快速开始

### 方式一：Docker Compose 完整启动

```bash
cp .env.example .env
docker compose up -d --build
```

启动后访问：

- 前端工作台：`http://localhost:5173`
- Nginx 网关：`http://localhost`
- 后端文档：`http://localhost:8000/docs`
- Prometheus：`http://localhost:9090`
- Ollama：`http://localhost:11434`

### 方式二：本地开发启动

后端：

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

前端：

```bash
cd frontend
npm install
npm run dev
```

### 方式三：本地 Ollama 模式

```bash
ollama pull qwen3:1.7b
ollama pull qwen3-embedding:0.6b
ollama pull qwen2.5vl:3b
```

然后配置：

```env
LLM_PROVIDER=ollama
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=qwen3:1.7b
VISION_MODEL=qwen2.5vl:3b
EMBEDDING_MODEL=qwen3-embedding:0.6b
```

## 样例数据

当前仓库提供了以下样例知识：

- `expense-policy.md`
- `product-manual.md`
- `ops-weekly-report.md`

可通过前端“导入样例知识”按钮或接口一键导入。

## 主要接口

### 系统接口

- `GET /api/v1/health`
- `GET /api/v1/system/overview`
- `GET /api/v1/system/agents`
- `GET /api/v1/system/policy`

### 知识库接口

- `POST /api/v1/knowledge/upload`
- `GET /api/v1/knowledge/documents`
- `GET /api/v1/knowledge/documents/{document_id}`
- `GET /api/v1/knowledge/documents/{document_id}/chunks`
- `PATCH /api/v1/knowledge/documents/{document_id}`
- `DELETE /api/v1/knowledge/documents/{document_id}`
- `POST /api/v1/knowledge/documents/{document_id}/reindex`
- `POST /api/v1/knowledge/bootstrap-samples`
- `POST /api/v1/knowledge/rebuild-embeddings`
- `POST /api/v1/knowledge/search`

### 会话与问答接口

- `POST /api/v1/chat/sessions`
- `GET /api/v1/chat/sessions`
- `GET /api/v1/chat/sessions/{session_id}`
- `DELETE /api/v1/chat/sessions/{session_id}`
- `POST /api/v1/chat/query`
- `POST /api/v1/chat/feedback`

详细说明见 [docs/api.md](/Users/mac/Documents/Aoffer/program/agentic-knowledge-hub/docs/api.md)。

## 联调与验证结果

当前项目已经完成以下联调验证：

- 前端构建通过
- 后端核心流程可启动
- `MySQL / Redis / Milvus / Ollama / Nginx / Prometheus` 已完成容器化联调
- `Ollama` 本地模型拉取完成：文本、嵌入、视觉模型均可用
- 问答主链路已验证：
  - 首问返回答案、引用片段、Trace、置信提示
  - 二次相同提问命中缓存
- `Milvus` 已完成模型切换后的向量重建与维度兼容处理

## 常见问题

### 1. 前端提示“接口请求到了 HTML 页面”

通常是下面两种原因：

- 前端静态服务没有配置 `/api` 代理
- 本机另一个 `Vite` 进程占用了 `localhost:5173`

建议：

```bash
lsof -nP -iTCP:5173 -sTCP:LISTEN
curl -i http://localhost:5173/api/v1/health
```

如果返回的是 HTML，而不是 JSON，请关闭占用 `5173` 的其他开发服务。

### 2. Milvus 报向量维度不一致

发生在切换 embedding 模型后。当前项目已提供：

- 自动识别维度不匹配
- 自动重建集合
- 通过 `POST /api/v1/knowledge/rebuild-embeddings` 重算全量向量

### 3. Python 版本兼容问题

建议使用：

- `Python 3.11`
- `Python 3.12`

不建议直接使用 `Python 3.14` 作为默认开发环境。

## 文档索引

- 开发说明：[docs/development.md](/Users/mac/Documents/Aoffer/program/agentic-knowledge-hub/docs/development.md)
- 架构说明：[docs/architecture.md](/Users/mac/Documents/Aoffer/program/agentic-knowledge-hub/docs/architecture.md)
- API 文档：[docs/api.md](/Users/mac/Documents/Aoffer/program/agentic-knowledge-hub/docs/api.md)

## 后续可扩展方向

- 接入企业统一登录与权限系统
- 增加 OCR、表格结构化抽取、截图问答
- 增加文档版本管理与增量索引
- 增加租户级隔离、多知识库路由
- 增加 Agent 可视化大屏和检索召回分析
- 增加评测集、离线评估与质量回归流程
