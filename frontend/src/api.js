const API_BASE = import.meta.env.VITE_API_BASE || "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "Request failed");
  }
  if (!contentType.includes("application/json")) {
    const text = await response.text();
    if (text.trim().startsWith("<!doctype") || text.trim().startsWith("<html")) {
      throw new Error("前端接口请求到了 HTML 页面，请检查 /api 代理或网关配置。");
    }
    throw new Error("接口未返回 JSON 数据。");
  }
  return response.json();
}

export async function getOverview(userId) {
  const query = new URLSearchParams({ user_id: userId }).toString();
  return request(`/api/v1/system/overview?${query}`);
}

export async function getAgents() {
  return request("/api/v1/system/agents");
}

export async function getPolicyOverview() {
  return request("/api/v1/system/policy");
}

export async function createSession(userId, permissionScope = "public", title = null) {
  return request("/api/v1/chat/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: userId, permission_scope: permissionScope, title })
  });
}

export async function listSessions(userId) {
  const query = new URLSearchParams({ user_id: userId }).toString();
  return request(`/api/v1/chat/sessions?${query}`);
}

export async function getSession(sessionId) {
  return request(`/api/v1/chat/sessions/${sessionId}`);
}

export async function deleteSession(sessionId) {
  return request(`/api/v1/chat/sessions/${sessionId}`, {
    method: "DELETE"
  });
}

export async function askQuestion(payload) {
  return request("/api/v1/chat/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
}

export async function submitChatFeedback(payload) {
  return request("/api/v1/chat/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
}

export async function listDocuments() {
  return request("/api/v1/knowledge/documents");
}

export async function getDocumentChunks(documentId) {
  return request(`/api/v1/knowledge/documents/${documentId}/chunks`);
}

export async function uploadDocument(file, permissionScope) {
  const form = new FormData();
  form.append("file", file);
  const query = new URLSearchParams({ permission_scope: permissionScope }).toString();
  return request(`/api/v1/knowledge/upload?${query}`, {
    method: "POST",
    body: form
  });
}

export async function bootstrapSamples() {
  return request("/api/v1/knowledge/bootstrap-samples", {
    method: "POST"
  });
}

export async function deleteDocument(documentId) {
  return request(`/api/v1/knowledge/documents/${documentId}`, {
    method: "DELETE"
  });
}

export async function reindexDocument(documentId) {
  return request(`/api/v1/knowledge/documents/${documentId}/reindex`, {
    method: "POST"
  });
}

export async function searchKnowledge(payload) {
  return request("/api/v1/knowledge/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
}
