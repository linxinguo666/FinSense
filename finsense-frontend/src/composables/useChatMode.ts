import { ChatMode, type SessionState } from "@/types/file-upload";
import { computed, readonly, ref, watch, type Ref } from "vue";

export interface UseChatModeReturn {
  // State
  currentMode: Readonly<Ref<ChatMode>>;
  sessionHasEverUploadedFiles: Readonly<Ref<boolean>>;
  sessionId: Readonly<Ref<number | null>>;

  // Computed
  isRagMode: Readonly<Ref<boolean>>;
  isNormalMode: Readonly<Ref<boolean>>;

  // Methods
  setSessionId: (sessionId: number | null) => void;
  markSessionAsHavingFiles: () => void;
  resetSessionState: () => void;
  updateModeBasedOnFiles: (hasCurrentFiles: boolean) => void;
  persistSessionState: () => void;
  loadSessionState: (sessionId: number) => void;
}

// Session state storage key prefix
const SESSION_STATE_KEY_PREFIX = "chat_session_state_";

// Global state for current session
const sessionId = ref<number | null>(null);
const sessionHasEverUploadedFiles = ref<boolean>(false);
const currentMode = ref<ChatMode>(ChatMode.NORMAL);

/**
 * Chat mode management composable
 * Handles session-level mode state management, mode switching logic, and persistence
 */
export function useChatMode(): UseChatModeReturn {
  // Computed properties
  const isRagMode = computed(() => currentMode.value === ChatMode.RAG);
  const isNormalMode = computed(() => currentMode.value === ChatMode.NORMAL);

  /**
   * Set the current session ID and load its state
   */
  const setSessionId = (newSessionId: number | null) => {
    if (sessionId.value === newSessionId) {
      return; // No change needed
    }

    // Save current session state before switching
    if (sessionId.value !== null) {
      persistSessionState();
    }

    sessionId.value = newSessionId;

    if (newSessionId !== null) {
      loadSessionState(newSessionId);
    } else {
      // Reset state for new session
      resetSessionState();
    }
  };

  /**
   * Mark the current session as having uploaded files
   * This triggers the switch to RAG mode and persists the state
   */
  const markSessionAsHavingFiles = () => {
    if (!sessionHasEverUploadedFiles.value) {
      sessionHasEverUploadedFiles.value = true;
      currentMode.value = ChatMode.RAG;
      persistSessionState();
    }
  };

  /**
   * Reset session state to initial values
   * Used when starting a new session
   */
  const resetSessionState = () => {
    sessionHasEverUploadedFiles.value = false;
    currentMode.value = ChatMode.NORMAL;
  };

  /**
   * Update mode based on current file state and session history
   * This implements the core logic for mode switching
   */
  const updateModeBasedOnFiles = (hasCurrentFiles: boolean) => {
    // If session has ever uploaded files, always use RAG mode
    if (sessionHasEverUploadedFiles.value) {
      currentMode.value = ChatMode.RAG;
      return;
    }

    // If this is the first time uploading files in this session
    if (hasCurrentFiles && !sessionHasEverUploadedFiles.value) {
      markSessionAsHavingFiles();
      return;
    }

    // Default to normal mode for sessions that never had files
    currentMode.value = ChatMode.NORMAL;
  };

  /**
   * Persist current session state to localStorage
   */
  const persistSessionState = () => {
    if (sessionId.value === null) {
      return;
    }

    const sessionState: SessionState = {
      sessionId: sessionId.value,
      hasEverUploadedFiles: sessionHasEverUploadedFiles.value,
      currentMode: currentMode.value,
      messages: [], // Messages are handled separately
    };

    try {
      const key = `${SESSION_STATE_KEY_PREFIX}${sessionId.value}`;
      localStorage.setItem(key, JSON.stringify(sessionState));
    } catch (error) {
      console.error("Failed to persist session state:", error);
    }
  };

  /**
   * Load session state from localStorage
   */
  const loadSessionState = (targetSessionId: number) => {
    try {
      const key = `${SESSION_STATE_KEY_PREFIX}${targetSessionId}`;
      const storedState = localStorage.getItem(key);

      if (storedState) {
        const sessionState: SessionState = JSON.parse(storedState);

        // Validate the loaded state
        if (sessionState.sessionId === targetSessionId) {
          sessionHasEverUploadedFiles.value =
            sessionState.hasEverUploadedFiles || false;
          currentMode.value = sessionState.currentMode || ChatMode.NORMAL;

          // Ensure mode consistency
          if (
            sessionHasEverUploadedFiles.value &&
            currentMode.value === ChatMode.NORMAL
          ) {
            currentMode.value = ChatMode.RAG;
          }
        } else {
          // Invalid state, reset to defaults
          resetSessionState();
        }
      } else {
        // No stored state, reset to defaults
        resetSessionState();
      }
    } catch (error) {
      console.error("Failed to load session state:", error);
      resetSessionState();
    }
  };

  // Watch for changes in session state and persist automatically
  watch(
    [sessionHasEverUploadedFiles, currentMode],
    () => {
      if (sessionId.value !== null) {
        persistSessionState();
      }
    },
    { deep: true }
  );

  return {
    // State (readonly)
    currentMode: readonly(currentMode),
    sessionHasEverUploadedFiles: readonly(sessionHasEverUploadedFiles),
    sessionId: readonly(sessionId),

    // Computed
    isRagMode: readonly(isRagMode),
    isNormalMode: readonly(isNormalMode),

    // Methods
    setSessionId,
    markSessionAsHavingFiles,
    resetSessionState,
    updateModeBasedOnFiles,
    persistSessionState,
    loadSessionState,
  };
}

// Cleanup function to remove old session states (optional utility)
export function cleanupOldSessionStates(
  maxAge: number = 7 * 24 * 60 * 60 * 1000
) {
  try {
    const now = Date.now();
    const keysToRemove: string[] = [];

    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith(SESSION_STATE_KEY_PREFIX)) {
        try {
          const value = localStorage.getItem(key);
          if (value) {
            const state = JSON.parse(value);
            // If state doesn't have a timestamp, consider it old
            if (!state.timestamp || now - state.timestamp > maxAge) {
              keysToRemove.push(key);
            }
          }
        } catch (error) {
          // Invalid JSON, mark for removal
          keysToRemove.push(key);
        }
      }
    }

    keysToRemove.forEach((key) => localStorage.removeItem(key));

    if (keysToRemove.length > 0) {
      console.log(`Cleaned up ${keysToRemove.length} old session states`);
    }
  } catch (error) {
    console.error("Failed to cleanup old session states:", error);
  }
}
