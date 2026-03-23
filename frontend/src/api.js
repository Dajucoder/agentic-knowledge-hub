const API_BASE = import.meta.env.VITE_API_BASE || "";

function buildUrl(path) {
  return `${API_BASE}${path}`;
}

async function parseJsonResponse(response) {
  const contentType = response.headers.get("content-type") || "";
  if (response.status === 204) {
    return null;
  }
  if (!contentType.includes("application/json")) {
    const text = await response.text();
    if (text.trim().startsWith("<!doctype") || text.trim().startsWith("<html")) {
      throw new Error("前端接口请求到了 HTML 页面，请检查 /api 代理或网关配置。");
    }
    throw new Error(text || "接口未返回 JSON 数据。");
  }
  return response.json();
}

function extractErrorMessage(payload) {
  const detail = payload?.detail;
  if (!detail) {
    return "请求失败";
  }
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (!item) return "";
        if (typeof item === "string") return item;
        const location = Array.isArray(item.loc) ? item.loc.join(".") : "";
        const reason = item.msg || item.message || "参数校验失败";
        return location ? `${location}: ${reason}` : reason;
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join("; ");
    }
  }
  return typeof detail === "object" ? JSON.stringify(detail) : String(detail);
}

async function request(path, options = {}) {
  const response = await fetch(buildUrl(path), options);
  if (!response.ok) {
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        const payload = await response.json();
        throw new Error(extractErrorMessage(payload));
      } catch (error) {
        if (error instanceof Error) {
          throw error;
        }
      }
    }
    const text = await response.text();
    throw new Error(text || "请求失败");
  }
  return parseJsonResponse(response);
}

export async function getHealth() {
  return request("/api/v1/health");
}

export async function getOverview(userId) {
  const query = new URLSearchParams({ user_id: userId }).toString();
  return request(`/api/v1/system/overview?${query}`);
}

export async function getAgents() {
  return request("/api/v1/system/agents");
}

export async function getRuntimeConfig() {
  return request("/api/v1/system/runtime-config");
}

export async function updateRuntimeConfig(payload) {
  return request("/api/v1/system/runtime-config", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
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

export async function uploadDocument(file, permissionScope, onProgress) {
  const form = new FormData();
  form.append("file", file);
  const query = new URLSearchParams({ permission_scope: permissionScope }).toString();

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", buildUrl(`/api/v1/knowledge/upload?${query}`), true);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = async () => {
      if (xhr.status < 200 || xhr.status >= 300) {
        reject(new Error(xhr.responseText || "Upload failed"));
        return;
      }
      try {
        const contentType = xhr.getResponseHeader("content-type") || "";
        if (!contentType.includes("application/json")) {
          const text = xhr.responseText || "";
          if (text.trim().startsWith("<!doctype") || text.trim().startsWith("<html")) {
            reject(new Error("上传接口返回了 HTML 页面，请检查 /api 代理。"));
            return;
          }
          reject(new Error(text || "上传接口未返回 JSON"));
          return;
        }
        resolve(JSON.parse(xhr.responseText));
      } catch (error) {
        reject(error);
      }
    };
    xhr.onerror = () => reject(new Error("上传请求失败"));
    xhr.send(form);
  });
}

export async function bootstrapSamples() {
  return request("/api/v1/knowledge/bootstrap-samples", {
    method: "POST"
  });
}

export async function rebuildEmbeddings() {
  return request("/api/v1/knowledge/rebuild-embeddings", {
    method: "POST"
  });
}

export async function rechunkDocuments() {
  return request("/api/v1/knowledge/rechunk", {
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
