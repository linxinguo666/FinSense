import { computed, reactive, ref, watch } from "vue";
import { fileUploadService, validateFile } from "../api/fileService";
import type {
  FileState,
  UploadedFile,
  UploadProgress,
} from "../types/file-upload";

/**
 * File upload state management composable
 * Handles file upload, deletion, progress tracking, and error management
 */
export function useFileUpload(sessionId?: string | number) {
  // Core state
  const state = reactive<FileState>({
    uploadedFiles: [],
    uploadingFiles: new Map(),
    errors: [],
  });

  // Loading states
  const isUploading = ref(false);
  const hasUploadErrors = computed(() => state.errors.length > 0);
  const uploadCount = computed(() => state.uploadedFiles.length);
  const isUploadingAny = computed(() => state.uploadingFiles.size > 0);

  // Current session ID
  const currentSessionId = ref<string | number | null>(sessionId || null);

  /**
   * Set the current session ID
   */
  const setSessionId = (id: string | number | null) => {
    currentSessionId.value = id;
  };

  /**
   * Add an error message
   */
  const addError = (error: string) => {
    if (!state.errors.includes(error)) {
      state.errors.push(error);
    }
  };

  /**
   * Clear all errors
   */
  const clearErrors = () => {
    state.errors.splice(0, state.errors.length);
  };

  /**
   * Remove a specific error
   */
  const removeError = (error: string) => {
    const index = state.errors.indexOf(error);
    if (index > -1) {
      state.errors.splice(index, 1);
    }
  };

  /**
   * Update upload progress for a file
   */
  const updateUploadProgress = (
    fileId: string,
    progress: number,
    status: UploadProgress["status"] = "uploading"
  ) => {
    const existingProgress = state.uploadingFiles.get(fileId);
    if (existingProgress) {
      existingProgress.progress = progress;
      existingProgress.status = status;
    }
  };

  /**
   * Add a file to the uploading list
   */
  const addUploadingFile = (fileId: string, fileName: string) => {
    state.uploadingFiles.set(fileId, {
      fileId,
      fileName,
      progress: 0,
      status: "uploading",
    });
  };

  /**
   * Remove a file from the uploading list
   */
  const removeUploadingFile = (fileId: string) => {
    state.uploadingFiles.delete(fileId);
  };

  /**
   * Upload a single file
   */
  const uploadFile = async (
    file: File,
    createSessionCallback?: () => Promise<string | number | null>
  ): Promise<UploadedFile | null> => {
    // If no session ID and callback provided, try to create session
    if (!currentSessionId.value && createSessionCallback) {
      try {
        const newSessionId = await createSessionCallback();
        if (newSessionId) {
          currentSessionId.value = newSessionId;
        }
      } catch (error: any) {
        addError(error.message || "创建会话失败");
        return null;
      }
    }

    if (!currentSessionId.value) {
      addError("会话ID未设置，无法上传文件");
      return null;
    }

    // Validate file first
    const validation = validateFile(file);
    if (!validation.isValid) {
      addError(validation.message || "文件验证失败");
      return null;
    }

    // Generate temporary file ID for progress tracking
    const tempFileId = `temp-${Date.now()}-${Math.random().toString(36).substring(2, 11)}`;

    try {
      isUploading.value = true;
      addUploadingFile(tempFileId, file.name);
      clearErrors(); // Clear previous errors

      const response = await fileUploadService.uploadFile(
        file,
        currentSessionId.value,
        (progress) => updateUploadProgress(tempFileId, progress)
      );

      // Create uploaded file object
      const uploadedFile: UploadedFile = {
        id: response.fileId,
        name: response.fileName,
        size: response.fileSize,
        type: file.type,
        uploadedAt: new Date(),
      };

      // Add to uploaded files list
      state.uploadedFiles.push(uploadedFile);

      // Update progress to complete
      updateUploadProgress(tempFileId, 100, "success");

      // Remove from uploading list after a short delay to show completion
      setTimeout(() => {
        removeUploadingFile(tempFileId);
      }, 1000);

      return uploadedFile;
    } catch (error: any) {
      updateUploadProgress(tempFileId, 0, "error");
      addError(error.message || "文件上传失败");

      // Remove from uploading list after showing error
      setTimeout(() => {
        removeUploadingFile(tempFileId);
      }, 3000);

      return null;
    } finally {
      isUploading.value = false;
    }
  };

  /**
   * Upload multiple files
   */
  const uploadMultipleFiles = async (
    files: File[],
    createSessionCallback?: () => Promise<string | number | null>
  ): Promise<UploadedFile[]> => {
    // If no session ID and callback provided, try to create session
    if (!currentSessionId.value && createSessionCallback) {
      try {
        const newSessionId = await createSessionCallback();
        if (newSessionId) {
          currentSessionId.value = newSessionId;
        }
      } catch (error: any) {
        addError(error.message || "创建会话失败");
        return [];
      }
    }

    if (!currentSessionId.value) {
      addError("会话ID未设置，无法上传文件");
      return [];
    }

    const uploadedFiles: UploadedFile[] = [];
    isUploading.value = true;
    clearErrors();

    try {
      const results = await fileUploadService.uploadMultipleFiles(
        files,
        currentSessionId.value,
        (fileId, progress) => updateUploadProgress(fileId, progress),
        (uploadedFile) => {
          // Add successful upload to state
          state.uploadedFiles.push(uploadedFile);
          uploadedFiles.push(uploadedFile);
        },
        (fileName, error) => {
          // Add error for failed upload
          addError(`${fileName}: ${error}`);
        }
      );

      // The service returns the successful uploads, add them to our state if not already added
      for (const uploadedFile of results) {
        if (!state.uploadedFiles.find((f) => f.id === uploadedFile.id)) {
          state.uploadedFiles.push(uploadedFile);
        }
        if (!uploadedFiles.find((f) => f.id === uploadedFile.id)) {
          uploadedFiles.push(uploadedFile);
        }
      }

      return uploadedFiles;
    } catch (error: any) {
      addError(error.message || "批量上传失败");
      return uploadedFiles;
    } finally {
      isUploading.value = false;
    }
  };

  /**
   * Remove an uploaded file
   */
  const removeUploadedFile = async (fileId: string): Promise<boolean> => {
    if (!currentSessionId.value) {
      addError("会话ID未设置，无法删除文件");
      return false;
    }

    try {
      // Find the file in the uploaded files list
      const fileIndex = state.uploadedFiles.findIndex((f) => f.id === fileId);
      if (fileIndex === -1) {
        addError("文件未找到");
        return false;
      }

      // Remove from backend (optional - based on requirements, files might be kept until session ends)
      const success = await fileUploadService.deleteFile(
        fileId,
        currentSessionId.value.toString()
      );

      if (success) {
        // Remove from local state
        state.uploadedFiles.splice(fileIndex, 1);
        return true;
      } else {
        // Even if backend deletion fails, remove from local state
        // This matches requirement 3.2: "系统不应从服务器删除文件，直到会话结束"
        state.uploadedFiles.splice(fileIndex, 1);
        return true;
      }
    } catch (error: any) {
      addError(error.message || "删除文件失败");
      return false;
    }
  };

  /**
   * Clear all uploaded files (for session reset)
   */
  const clearUploadedFiles = () => {
    state.uploadedFiles.splice(0, state.uploadedFiles.length);
    state.uploadingFiles.clear();
    clearErrors();
  };

  /**
   * Get file by ID
   */
  const getFileById = (fileId: string): UploadedFile | undefined => {
    return state.uploadedFiles.find((f) => f.id === fileId);
  };

  /**
   * Check if a file is currently uploading
   */
  const isFileUploading = (fileName: string): boolean => {
    for (const progress of state.uploadingFiles.values()) {
      if (progress.fileName === fileName && progress.status === "uploading") {
        return true;
      }
    }
    return false;
  };

  /**
   * Get upload progress for a file
   */
  const getUploadProgress = (fileId: string): UploadProgress | undefined => {
    return state.uploadingFiles.get(fileId);
  };

  /**
   * Load existing files for the current session
   */
  const loadSessionFiles = async (): Promise<void> => {
    if (!currentSessionId.value) {
      return;
    }

    try {
      const files = await fileUploadService.getSessionFiles(
        currentSessionId.value
      );
      state.uploadedFiles.splice(0, state.uploadedFiles.length, ...files);
    } catch (error: any) {
      addError(error.message || "加载会话文件失败");
    }
  };

  /**
   * Handle file input change event
   */
  const handleFileInputChange = async (
    event: Event,
    createSessionCallback?: () => Promise<string | number | null>
  ): Promise<UploadedFile[]> => {
    const input = event.target as HTMLInputElement;
    const files = input.files;

    if (!files || files.length === 0) {
      return [];
    }

    const fileArray = Array.from(files);

    if (fileArray.length === 1) {
      const result = await uploadFile(fileArray[0], createSessionCallback);
      return result ? [result] : [];
    } else {
      return await uploadMultipleFiles(fileArray, createSessionCallback);
    }
  };

  /**
   * Handle drag and drop files
   */
  const handleDropFiles = async (
    files: FileList,
    createSessionCallback?: () => Promise<string | number | null>
  ): Promise<UploadedFile[]> => {
    const fileArray = Array.from(files);

    if (fileArray.length === 1) {
      const result = await uploadFile(fileArray[0], createSessionCallback);
      return result ? [result] : [];
    } else {
      return await uploadMultipleFiles(fileArray, createSessionCallback);
    }
  };

  // Watch for session ID changes to load files
  watch(
    currentSessionId,
    (newSessionId) => {
      if (newSessionId) {
        loadSessionFiles();
      } else {
        clearUploadedFiles();
      }
    },
    { immediate: true }
  );

  // Return the composable interface
  return {
    // State
    uploadedFiles: computed(() => state.uploadedFiles),
    uploadingFiles: computed(() => Array.from(state.uploadingFiles.values())),
    errors: computed(() => state.errors),

    // Computed properties
    isUploading: computed(() => isUploading.value),
    hasUploadErrors,
    uploadCount,
    isUploadingAny,

    // Session management
    currentSessionId: computed(() => currentSessionId.value),
    setSessionId,

    // File operations
    uploadFile,
    uploadMultipleFiles,
    removeUploadedFile,
    clearUploadedFiles,

    // Utility functions
    getFileById,
    isFileUploading,
    getUploadProgress,
    loadSessionFiles,

    // Event handlers
    handleFileInputChange,
    handleDropFiles,

    // Error management
    addError,
    clearErrors,
    removeError,
  };
}

// Export type for the composable return value
export type UseFileUploadReturn = ReturnType<typeof useFileUpload>;
