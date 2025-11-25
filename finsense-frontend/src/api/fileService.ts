import type { AxiosProgressEvent } from "axios";
import axios from "axios";
import type { FileUploadResponse, UploadedFile } from "../types/file-upload";
import { FileUploadError } from "../types/file-upload";

// File upload configuration
export const FILE_UPLOAD_CONFIG = {
  maxFileSize: 100 * 1024 * 1024, // 100MB
  allowedTypes: [
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
  ],
  allowedExtensions: [
    ".pdf",
    ".doc",
    ".docx",
    ".txt",
    ".csv",
    ".xls",
    ".xlsx",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
  ],
};

// File validation functions
export const validateFile = (
  file: File
): { isValid: boolean; error?: FileUploadError; message?: string } => {
  // Check file size
  if (file.size > FILE_UPLOAD_CONFIG.maxFileSize) {
    return {
      isValid: false,
      error: FileUploadError.FILE_TOO_LARGE,
      message: `文件大小不能超过 ${FILE_UPLOAD_CONFIG.maxFileSize / (1024 * 1024)}MB`,
    };
  }

  // Check file type
  const fileExtension = "." + (file.name.split(".").pop()?.toLowerCase() || "");
  if (
    !FILE_UPLOAD_CONFIG.allowedTypes.includes(file.type) &&
    !FILE_UPLOAD_CONFIG.allowedExtensions.includes(fileExtension)
  ) {
    return {
      isValid: false,
      error: FileUploadError.INVALID_FILE_TYPE,
      message: `不支持的文件类型。支持的格式：${FILE_UPLOAD_CONFIG.allowedExtensions.join(", ")}`,
    };
  }

  return { isValid: true };
};

// File upload service class
export class FileUploadService {
  private uploadProgressCallbacks: Map<string, (progress: number) => void> =
    new Map();

  /**
   * Upload a single file with progress tracking
   */
  async uploadFile(
    file: File,
    sessionId: string | number,
    onProgress?: (progress: number) => void
  ): Promise<FileUploadResponse> {
    // Validate file first
    const validation = validateFile(file);
    if (!validation.isValid) {
      throw new Error(validation.message || "File validation failed");
    }

    // Generate unique file ID for tracking
    const fileId = `${Date.now()}-${Math.random().toString(36).substring(2, 11)}`;

    // Store progress callback
    if (onProgress) {
      this.uploadProgressCallbacks.set(fileId, onProgress);
    }

    try {
      // Create FormData for file upload
      const formData = new FormData();
      formData.append("file", file);
      formData.append("session_id", sessionId.toString());

      // Upload file with progress tracking
      const response = await axios.post("/api/documents/upload", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
        onUploadProgress: (progressEvent: AxiosProgressEvent) => {
          if (progressEvent.total) {
            const progress = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            );
            const callback = this.uploadProgressCallbacks.get(fileId);
            if (callback) {
              callback(progress);
            }
          }
        },
      });

      // Clean up progress callback
      this.uploadProgressCallbacks.delete(fileId);

      // Backend returns DocumentUploadResponse
      if (response.data.document_id) {
        return {
          success: true,
          fileId: response.data.document_id,
          fileName: response.data.filename || file.name,
          fileSize: file.size,
          message: response.data.message,
        };
      } else {
        throw new Error(response.data.message || "Upload failed");
      }
    } catch (error: any) {
      // Clean up progress callback on error
      this.uploadProgressCallbacks.delete(fileId);

      // Handle different types of errors
      if (error.response) {
        // Server responded with error status
        const status = error.response.status;
        const message = error.response.data?.message || error.message;

        if (status === 413) {
          throw new Error("文件太大，请选择较小的文件");
        } else if (status === 415) {
          throw new Error("不支持的文件类型");
        } else if (status >= 500) {
          throw new Error("服务器错误，请稍后重试");
        } else {
          throw new Error(message || "上传失败");
        }
      } else if (error.request) {
        // Network error
        throw new Error("网络连接失败，请检查网络连接");
      } else {
        // Other errors
        throw new Error(error.message || "上传失败");
      }
    }
  }

  /**
   * Upload multiple files with progress tracking
   */
  async uploadMultipleFiles(
    files: File[],
    sessionId: string | number,
    onProgress?: (fileId: string, progress: number) => void,
    onFileComplete?: (file: UploadedFile) => void,
    onFileError?: (fileName: string, error: string) => void
  ): Promise<UploadedFile[]> {
    const uploadPromises = files.map(async (file) => {
      try {
        const fileId = `${Date.now()}-${Math.random().toString(36).substring(2, 11)}`;

        const response = await this.uploadFile(
          file,
          sessionId,
          onProgress ? (progress) => onProgress(fileId, progress) : undefined
        );

        const uploadedFile: UploadedFile = {
          id: response.fileId,
          name: response.fileName,
          size: response.fileSize,
          type: file.type,
          uploadedAt: new Date(),
        };

        if (onFileComplete) {
          onFileComplete(uploadedFile);
        }

        return uploadedFile;
      } catch (error: any) {
        if (onFileError) {
          onFileError(file.name, error.message);
        }
        throw error;
      }
    });

    // Wait for all uploads to complete
    const results = await Promise.allSettled(uploadPromises);

    // Return only successful uploads
    return results
      .filter(
        (result): result is PromiseFulfilledResult<UploadedFile> =>
          result.status === "fulfilled"
      )
      .map((result) => result.value);
  }

  /**
   * Delete an uploaded file
   */
  async deleteFile(fileId: string, sessionId: string): Promise<boolean> {
    try {
      const response = await axios.delete(
        `/api/documents/${fileId}?session_id=${sessionId}`,
        {
          headers: { "Content-Type": "application/json" },
        }
      );

      return response.data.message !== undefined;
    } catch (error: any) {
      console.error("Failed to delete file:", error);
      return false;
    }
  }

  /**
   * Get file information
   */
  async getFileInfo(
    fileId: string,
    sessionId: string
  ): Promise<UploadedFile | null> {
    try {
      const response = await axios.get(
        `/api/documents/${fileId}/status?session_id=${sessionId}`,
        {
          headers: { "Content-Type": "application/json" },
        }
      );

      if (response.data.document_id) {
        return {
          id: response.data.document_id,
          name: response.data.filename,
          size: 0, // Backend doesn't return file size in status endpoint
          type: "", // Backend doesn't return file type in status endpoint
          uploadedAt: new Date(response.data.created_at),
        };
      }

      return null;
    } catch (error: any) {
      console.error("Failed to get file info:", error);
      return null;
    }
  }

  /**
   * Get all files for a session
   */
  async getSessionFiles(sessionId: string | number): Promise<UploadedFile[]> {
    try {
      const response = await axios.get(`/api/documents/session/${sessionId}`, {
        headers: { "Content-Type": "application/json" },
      });

      if (response.data.documents) {
        return response.data.documents.map((doc: any) => ({
          id: doc.id,
          name: doc.filename,
          size: doc.file_size,
          type: doc.file_type,
          uploadedAt: new Date(doc.created_at),
        }));
      }

      return [];
    } catch (error: any) {
      console.error("Failed to get session files:", error);
      return [];
    }
  }

  /**
   * Cancel ongoing upload (if supported)
   */
  cancelUpload(fileId: string): void {
    this.uploadProgressCallbacks.delete(fileId);
    // Note: Actual cancellation would require storing AbortController instances
    // This is a simplified implementation
  }

  /**
   * Format file size for display
   */
  static formatFileSize(bytes: number): string {
    if (bytes === 0) return "0 Bytes";

    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));

    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  }

  /**
   * Get file type icon class (for UI)
   */
  static getFileTypeIcon(fileType: string): string {
    if (fileType.startsWith("image/")) return "image";
    if (fileType.includes("pdf")) return "pdf";
    if (fileType.includes("word") || fileType.includes("document"))
      return "document";
    if (fileType.includes("sheet") || fileType.includes("excel"))
      return "spreadsheet";
    if (fileType.includes("text")) return "text";
    return "file";
  }
}

// Create singleton instance
export const fileUploadService = new FileUploadService();

// Export utility functions
// (All exports are already declared above)

// Additional utility functions for file handling

/**
 * Check if a file type is an image
 */
export const isImageFile = (fileType: string): boolean => {
  return fileType.startsWith("image/");
};

/**
 * Check if a file type is a document
 */
export const isDocumentFile = (fileType: string): boolean => {
  const documentTypes = [
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  ];
  return documentTypes.includes(fileType);
};

/**
 * Get human-readable file type description
 */
export const getFileTypeDescription = (fileType: string): string => {
  const typeMap: Record<string, string> = {
    "application/pdf": "PDF 文档",
    "application/msword": "Word 文档",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
      "Word 文档",
    "text/plain": "文本文件",
    "text/csv": "CSV 文件",
    "application/vnd.ms-excel": "Excel 表格",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
      "Excel 表格",
    "image/jpeg": "JPEG 图片",
    "image/png": "PNG 图片",
    "image/gif": "GIF 图片",
    "image/webp": "WebP 图片",
  };

  return typeMap[fileType] || "未知文件类型";
};

/**
 * Generate a preview URL for uploaded files (if supported by backend)
 */
export const getFilePreviewUrl = (fileId: string): string => {
  return `/api/documents/${fileId}/preview`;
};

/**
 * Generate a download URL for uploaded files
 */
export const getFileDownloadUrl = (fileId: string): string => {
  return `/api/documents/${fileId}/download`;
};
