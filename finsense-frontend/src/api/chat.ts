import axios from "axios";

export interface ChatRequest {
  user_id: number;
  message: string;
  session_id: number | null;
  file_ids?: string[]; // 新增：文件ID列表
  use_rag?: boolean; // 新增：是否使用RAG
}

export interface RAGChatRequest {
  user_id: number;
  message: string;
  session_id: number | null;
  use_documents: boolean;
}

export interface ChatResponse {
  success: boolean;
  response: string;
  session_id: number;
  title?: string;
  message_id?: string;
  timestamp?: string;
}

export interface RAGChatResponse {
  response: string;
  session_id: number;
  title?: string;
  has_document_context: boolean;
  document_sources?: any[] | null;
}

export interface UserSessionsResponse {
  sessions: ChatSessionSimple[];
  total: number;
}

export interface ChatSessionSimple {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatSessionDetail {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessageOut[];
}

export interface ChatMessageOut {
  id: number;
  role: string;
  content: string;
  created_at: string;
}

export const chat = (chatRequest: ChatRequest, signal?: AbortSignal) => {
  return axios
    .post("/api/chat/chat", chatRequest, {
      headers: { "Content-Type": "application/json" },
      signal,
    })
    .then((res) => {
      return res;
    });
};

export const ragChat = (chatRequest: RAGChatRequest, signal?: AbortSignal) => {
  return axios
    .post("/api/chat/rag", chatRequest, {
      headers: { "Content-Type": "application/json" },
      signal,
    })
    .then((res) => {
      return res;
    });
};

export const getUserSessions = (user_id: number) => {
  return axios
    .get(`/api/chat/sessions/${user_id}`, {
      headers: { "Content-Type": "application/json" },
    })
    .then((res) => {
      return res;
    });
};

export const getSessionDetail = (session_id: number) => {
  return axios
    .get(`/api/chat/session/${session_id}`, {
      headers: { "Content-Type": "application/json" },
    })
    .then((res) => {
      return res;
    });
};

export const deleteSession = (session_id: number, user_id: number) => {
  return axios
    .delete(`/api/chat/session/${session_id}/${user_id}`, {
      headers: { "Content-Type": "application/json" },
    })
    .then((res) => {
      return res;
    });
};

export interface CreateSessionResponse {
  session_id: number;
  user_id: number;
  created_at: string;
  message: string;
}

export const createNewSession = (user_id: number) => {
  return axios
    .post(
      `/api/chat/session/create`,
      { user_id },
      {
        headers: { "Content-Type": "application/json" },
      }
    )
    .then((res) => {
      return res;
    });
};

// ============== Streaming (SSE over fetch) ==============
export interface StreamHandlers {
  onChunk?: (chunk: string) => void;
  onMeta?: (meta: any) => void;
  onDone?: (full: string) => void;
  onError?: (err: any) => void;
}

export async function streamChat(
  chatRequest: ChatRequest,
  opts: { signal?: AbortSignal } & StreamHandlers = {}
) {
  const base = (axios.defaults.baseURL || window.location.origin).replace(/\/$/, "");
  const url = `${base}/api/chat/chat/stream`;
  const resp = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(chatRequest),
    signal: opts.signal,
  });

  if (!resp.ok || !resp.body) {
    const err = new Error(`HTTP ${resp.status}`);
    opts.onError?.(err);
    throw err;
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let full = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";

      for (const frame of frames) {
        const lines = frame.split("\n");
        let event: string | undefined;
        let data = "";
        for (const line of lines) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          if (line.startsWith("data:")) data += line.slice(5).trim();
        }

        if (event === "meta") {
          try {
            opts.onMeta?.(JSON.parse(data));
          } catch {
            opts.onMeta?.(data);
          }
          continue;
        }
        if (event === "end" && data === "[DONE]") {
          opts.onDone?.(full);
          return full;
        }
        if (data) {
          full += data;
          opts.onChunk?.(data);
        }
      }
    }

    opts.onDone?.(full);
    return full;
  } catch (err) {
    opts.onError?.(err);
    throw err;
  } finally {
    try { reader.releaseLock(); } catch {}
  }
}
