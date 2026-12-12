import type { SourceChunk } from "../types/chat";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8001";

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Server error: ${response.status}`);
  }

  return response.json();
}

export interface UploadResponse {
  filename: string;
  chunks_added: number;
  message: string;
}

export const uploadPDF = async (file: File): Promise<UploadResponse> => {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_URL}/api/v1/ingest`, {
    method: "POST",
    body: formData,
  });

  return handleResponse<UploadResponse>(response);
};

export const createNewChat = async (): Promise<{ session_id: string }> => {
  const response = await fetch(`${API_URL}/api/v1/chats/new`, {
    method: "POST",
  });

  return handleResponse(response);
};

export const getChatSessions = async () => {
  const response = await fetch(`${API_URL}/api/v1/chats`);
  return handleResponse<{
    chats: {
      session_id: string;
      title: string;
      updated_at?: string;
    }[];
  }>(response);
};

export const getChatHistory = async (sessionId: string) => {
  const response = await fetch(
    `${API_URL}/api/v1/chats/${encodeURIComponent(sessionId)}`,
  );

  return handleResponse<{
    session_id: string;
    messages: {
      id?: string;
      role: "user" | "assistant";
      content: string;
      sources?: SourceChunk[];
      timestamp?: string;
    }[];
  }>(response);
};

export const deleteChatSession = async (sessionId: string) => {
  const response = await fetch(
    `${API_URL}/api/v1/chats/${encodeURIComponent(sessionId)}`,
    { method: "DELETE" },
  );

  return handleResponse(response);
};

export interface AvailableFile {
  [key: string]: unknown;
}

export type AnswerMethod = "llm" | "rule_based";

export const getFiles = async (): Promise<AvailableFile[]> => {
  const response = await fetch(`${API_URL}/api/v1/files/`);
  const data = await handleResponse<
    AvailableFile[] | { files: AvailableFile[] }
  >(response);

  return Array.isArray(data) ? data : data.files;
};

export const deleteFile = async (filename: string): Promise<void> => {
  const response = await fetch(
    `${API_URL}/api/v1/files/${encodeURIComponent(filename)}`,
    {
      method: "DELETE",
    }
  );

  await handleResponse(response);
};

export const askQuestion = async (
  query: string,
  sessionId: string,
  top_k = 5,
  method: AnswerMethod = "llm",
) => {
  const params = new URLSearchParams({
    query,
    session_id: sessionId,
    top_k: String(top_k),
    method: String(method)
  });

  const response = await fetch(`${API_URL}/api/v1/ask?${params.toString()}`, {
    method: "POST",
  });

  return handleResponse<{
    query: string;
    answer: string;
    sources?: SourceChunk[];
    session_id: string;
  }>(response);
};
