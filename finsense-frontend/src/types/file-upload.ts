// File upload related types and interfaces

export interface UploadedFile {
  id: string;
  name: string;
  size: number;
  type: string;
  uploadedAt: Date;
}

export interface UploadProgress {
  fileId: string;
  fileName: string;
  progress: number;
  status: "uploading" | "success" | "error";
}

export const ChatMode = {
  NORMAL: "normal",
  RAG: "rag",
} as const;

export type ChatMode = (typeof ChatMode)[keyof typeof ChatMode];

export interface FileState {
  uploadedFiles: UploadedFile[];
  uploadingFiles: Map<string, UploadProgress>;
  errors: string[];
}

export interface SessionState {
  sessionId: number | null;
  hasEverUploadedFiles: boolean;
  currentMode: ChatMode;
  messages: Message[];
}

// Extended Message interface to include file attachments and mode
export interface Message {
  id: number;
  role: string;
  content: string;
  created_at: string;
  timestamp?: string;
  attachedFiles?: UploadedFile[];
  mode?: ChatMode;
}

// File upload API interfaces
export interface FileUploadRequest {
  file: File;
  sessionId: string;
}

export interface FileUploadResponse {
  success: boolean;
  fileId: string;
  fileName: string;
  fileSize: number;
  message?: string;
}

// Error handling
export const FileUploadError = {
  FILE_TOO_LARGE: "FILE_TOO_LARGE",
  INVALID_FILE_TYPE: "INVALID_FILE_TYPE",
  UPLOAD_FAILED: "UPLOAD_FAILED",
  NETWORK_ERROR: "NETWORK_ERROR",
  SERVER_ERROR: "SERVER_ERROR",
} as const;

export type FileUploadError =
  (typeof FileUploadError)[keyof typeof FileUploadError];
