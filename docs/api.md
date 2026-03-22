# API 文档

接口前缀：`/api/v1`

## 1. 系统接口

### 1.1 健康检查

- 方法：`GET`
- 路径：`/health`

响应示例：

```json
{
  "status": "ok",
  "app": "agentic-knowledge-hub",
  "env": "development"
}
```

### 1.2 系统总览

- 方法：`GET`
- 路径：`/system/overview`
- 参数：
  - `user_id`

返回：

- 知识文档统计
- 最近文档
- 最近会话
- 样例问题

### 1.3 Agent 列表

- 方法：`GET`
- 路径：`/system/agents`

### 1.4 策略反馈概览

- 方法：`GET`
- 路径：`/system/policy`

## 2. 知识库接口

### 2.1 上传文档

- 方法：`POST`
- 路径：`/knowledge/upload`
- 请求：`multipart/form-data`
- 参数：
  - `file`
  - `permission_scope`

### 2.2 文档列表

- 方法：`GET`
- 路径：`/knowledge/documents`

### 2.3 文档详情

- 方法：`GET`
- 路径：`/knowledge/documents/{document_id}`

### 2.4 文档片段列表

- 方法：`GET`
- 路径：`/knowledge/documents/{document_id}/chunks`

### 2.5 更新文档信息

- 方法：`PATCH`
- 路径：`/knowledge/documents/{document_id}`

请求示例：

```json
{
  "permission_scope": "finance",
  "tags": ["制度", "财务"],
  "summary": "财务制度文档"
}
```

### 2.6 删除文档

- 方法：`DELETE`
- 路径：`/knowledge/documents/{document_id}`

### 2.7 重建单个文档索引

- 方法：`POST`
- 路径：`/knowledge/documents/{document_id}/reindex`

### 2.8 导入样例知识

- 方法：`POST`
- 路径：`/knowledge/bootstrap-samples`

### 2.9 重建全量 Embedding

- 方法：`POST`
- 路径：`/knowledge/rebuild-embeddings`

### 2.10 知识检索

- 方法：`POST`
- 路径：`/knowledge/search`

请求示例：

```json
{
  "query": "报销制度中的住宿标准",
  "permission_scope": "public",
  "top_k": 6
}
```

## 3. 会话接口

### 3.1 创建会话

- 方法：`POST`
- 路径：`/chat/sessions`

请求示例：

```json
{
  "user_id": "demo-user",
  "permission_scope": "public",
  "title": "默认演示会话"
}
```

### 3.2 会话列表

- 方法：`GET`
- 路径：`/chat/sessions`
- 参数：
  - `user_id`

### 3.3 会话详情

- 方法：`GET`
- 路径：`/chat/sessions/{session_id}`

### 3.4 删除会话

- 方法：`DELETE`
- 路径：`/chat/sessions/{session_id}`

## 4. 问答接口

### 4.1 发起问答

- 方法：`POST`
- 路径：`/chat/query`

请求示例：

```json
{
  "session_id": "session-id",
  "user_id": "demo-user",
  "permission_scope": "public",
  "question": "报销制度中差旅住宿标准和审批流程是什么？"
}
```

响应重点字段：

- `answer`
- `confidence`
- `citations`
- `route`
- `warning`
- `follow_up_questions`
- `agent_trace`
- `cache_hit`

### 4.2 问答反馈

- 方法：`POST`
- 路径：`/chat/feedback`

请求示例：

```json
{
  "session_id": "session-id",
  "question": "报销制度中差旅住宿标准和审批流程是什么？",
  "answer": "回答内容",
  "route": "workflow",
  "score": 5,
  "comment": "回答准确"
}
```

## 5. 调试接口建议

推荐联调顺序：

1. `GET /health`
2. `POST /knowledge/bootstrap-samples`
3. `GET /knowledge/documents`
4. `POST /chat/sessions`
5. `POST /chat/query`
6. `POST /chat/feedback`

## 6. 常见返回字段

### citation

- `document_id`
- `document_name`
- `content`
- `page`
- `score`

### agent_trace

- `agent`
- `status`
- `summary`

## 7. 错误排查

如果前端报：

- `Unexpected token '<'`

通常不是后端 JSON 结构问题，而是：

- 前端请求到了 HTML 页面
- `/api` 没有代理到后端
- `localhost:5173` 被其他 Vite 服务占用
