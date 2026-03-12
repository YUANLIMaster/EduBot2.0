const API_BASE = process.env.NEXT_PUBLIC_NANOBOT_API_BASE || "http://127.0.0.1:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`API ${path} failed: ${resp.status} ${text}`);
  }
  return resp.json() as Promise<T>;
}

export async function getSystemInfo() {
  return request<{ workspace: string; model: string; provider: string; education_enabled: boolean }>("/api/system/info");
}

export async function listSkills() {
  return request<{ skills: Array<{ name: string; path: string; source: string }> }>("/api/skills");
}

export async function getSkill(name: string) {
  return request<{ name: string; source: string; path: string; content: string }>(
    `/api/skills/${encodeURIComponent(name)}`
  );
}

export async function updateSkill(name: string, content: string, source = "auto") {
  return request<{ status: string; name: string; path: string }>(
    `/api/skills/${encodeURIComponent(name)}`,
    {
      method: "PUT",
      body: JSON.stringify({ content, source }),
    }
  );
}

export async function listMcpServers() {
  return request<{
    servers: Array<{ name: string; type: string; url?: string; command?: string }>;
  }>("/api/mcp/servers");
}

export async function getMcpConfig() {
  return request<{ servers: Record<string, unknown> }>("/api/mcp/config");
}

export async function updateMcpConfig(servers: Record<string, unknown>) {
  return request<{ status: string; servers: string[] }>("/api/mcp/config", {
    method: "PUT",
    body: JSON.stringify({ servers }),
  });
}

export async function sendChat(message: string, sessionKey: string) {
  return request<{ response: string; trace?: Array<{ kind: string; emoji: string; title: string; content: string }> }>("/api/chat/send", {
    method: "POST",
    body: JSON.stringify({ message, session_key: sessionKey }),
  });
}

export async function getChatHistory(sessionKey: string) {
  return request<{
    status: string;
    session_key: string;
    messages: Array<{
      role: "user" | "assistant";
      content: string;
      timestamp?: string;
      traces?: Array<{ kind: string; emoji: string; title: string; content: string }>;
    }>;
  }>(`/api/chat/history?session_key=${encodeURIComponent(sessionKey)}`);
}

export async function clearChatHistory(sessionKey: string) {
  return request<{ status: string; session_key: string }>(
    `/api/chat/clear?session_key=${encodeURIComponent(sessionKey)}`,
    { method: "POST" }
  );
}

export async function getConfig() {
  return request<Record<string, unknown>>("/api/config");
}

export async function updateConfig(data: Record<string, unknown>) {
  return request<{ status: string }>("/api/config", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function listFiles(path = ".") {
  return request<{ entries: Array<{ name: string; path: string; is_dir: boolean }> }>(`/api/files?path=${encodeURIComponent(path)}`);
}

export async function readFile(path: string) {
  return request<{ path: string; content: string }>(`/api/files/content?path=${encodeURIComponent(path)}`);
}

export async function writeFile(path: string, content: string) {
  return request<{ status: string; path: string }>(`/api/files/content?path=${encodeURIComponent(path)}`, {
    method: "PUT",
    body: JSON.stringify({ content }),
  });
}

export async function listDocuments() {
  return request<Record<string, unknown>>("/api/documents");
}

export async function importDocument(path: string, subject = "", grade = "") {
  return request<Record<string, unknown>>("/api/documents/import", {
    method: "POST",
    body: JSON.stringify({ path, subject, grade }),
  });
}

export async function queryDocuments(
  query: string,
  mode: "vector" | "index" = "vector",
  topK = 5,
  subject = "",
  grade = ""
) {
  return request<{
    status: string;
    mode: "vector" | "index";
    query: string;
    results: Array<Record<string, unknown>>;
  }>("/api/documents/query", {
    method: "POST",
    body: JSON.stringify({ query, mode, top_k: topK, subject, grade }),
  });
}

export async function uploadFile(file: File, targetDir = "documents/uploads") {
  const form = new FormData();
  form.append("file", file);
  const resp = await fetch(
    `${API_BASE}/api/files/upload?target_dir=${encodeURIComponent(targetDir)}`,
    { method: "POST", body: form, cache: "no-store" }
  );
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`uploadFile failed: ${resp.status} ${text}`);
  }
  return resp.json() as Promise<{ status: string; path: string; size: number }>;
}

export async function queryMediaTask(taskId: string, wait = false) {
  return request<Record<string, unknown>>(
    `/api/media/tasks/${encodeURIComponent(taskId)}?wait=${wait}`
  );
}
