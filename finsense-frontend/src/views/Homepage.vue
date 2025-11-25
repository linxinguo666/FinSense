<template>
  <div class="homepage-container">
    <!-- 左侧边栏 -->
    <Sidebar
      :is-sidebar-expanded="isSidebarExpanded"
      :is-logged-in="isLoggedIn"
      :user="user"
      :chat-history="chatHistory"
      :current-chat-id="currentChatId"
      :newly-created-chat-id="newlyCreatedChatId"
      :title-updated-chat-id="titleUpdatedChatId"
      @toggle="toggleSidebar"
      @new-chat="startNewChat"
      @open-chat="openChat"
      @delete-chat="deleteChat"
      @logout="logout"
      @show-login="showLogin"
      @show-register="showRegister"
    />

    <!-- 主内容区域 -->
    <div class="main-content">
      <!-- 聊天内容区域 -->
      <div
        class="chat-area"
        :class="{ 'chat-area-empty': messages.length === 0 }"
      >
        <!-- 空状态 - 显示提示信息 -->
        <div v-if="messages.length === 0" class="empty-state">
          <div class="empty-state-content">
            <div class="welcome-icon">
              <Sparkles class="icon-lg" />
            </div>
            <h2 class="welcome-title">
              欢迎使用 FinSense
            </h2>
            <p class="welcome-subtitle">
              您的智能金融助手，随时为您提供专业的金融分析和建议
            </p>
          </div>

          <div class="suggestions-grid">
            <Card
              v-for="suggestion in suggestions"
              :key="suggestion.id"
              class="suggestion-card"
            >
              <div class="suggestion-content">
                <div class="suggestion-icon">
                  <component
                    :is="suggestion.icon"
                    class="icon-md"
                  />
                </div>
                <div class="suggestion-text">
                  <h3 class="suggestion-title">
                    {{ suggestion.title }}
                  </h3>
                  <p class="suggestion-description">
                    {{ suggestion.description }}
                  </p>
                </div>
              </div>
            </Card>
          </div>
        </div>

        <!-- 聊天消息 -->
        <div v-else class="messages-container">
          <!-- 消息加载指示器 -->
          <div v-if="isLoadingMessages" class="loading-indicator">
            <div class="loading-content">
              <div class="spinner"></div>
              <span class="loading-text">正在加载聊天记录...</span>
            </div>
          </div>
          <div
            v-for="message in messages"
            :key="message.id"
            class="message-wrapper"
            :class="{ 'message-wrapper-user': message.role === 'user' }"
          >
            <div v-if="message.role === 'assistant'" class="message-avatar">
              <div class="assistant-avatar">
                <Bot class="icon-sm" />
              </div>
            </div>

            <div
              class="message-bubble"
              :class="{
                'message-bubble-user': message.role === 'user',
                'message-bubble-assistant': message.role === 'assistant'
              }"
            >
              <MarkdownRenderer
                :key="message.id + '-' + (message.content ? message.content.length : 0) + '-' + renderBump"
                :content="message.content"
                class="message-content"
              />
              <div class="message-timestamp">{{ message.timestamp }}</div>
            </div>

            <div v-if="message.role === 'user'" class="message-avatar">
              <Avatar class="user-message-avatar">
                <AvatarFallback
                  :class="
                    (isLoggedIn
                      ? getUserAvatarColor(user.name)
                      : 'bg-gradient-to-br from-gray-500 to-gray-600') +
                    ' user-avatar-fallback'
                  "
                  >{{
                    isLoggedIn ? getUserInitials(user.name) : "U"
                  }}</AvatarFallback
                >
              </Avatar>
            </div>
          </div>

          <!-- 正在输入指示器 -->
          <div v-if="isTyping" class="typing-indicator">
            <div class="typing-avatar">
              <Bot class="icon-sm" />
            </div>
            <div class="typing-bubble">
              <div class="typing-content">
                <div class="loading-spinner">
                  <div class="spinner-ring"></div>
                </div>
                <div class="typing-text-wrapper">
                  <span class="typing-text">请稍后</span>
                  <span class="typing-dots">
                    <span class="dot">.</span>
                    <span class="dot">.</span>
                    <span class="dot">.</span>
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 输入区域 - 固定在底部 -->
      <div class="input-area">
        <div class="input-container">
          <!-- 隐藏的文件输入 -->
          <input
            ref="fileInputRef"
            type="file"
            multiple
            accept=".pdf,.doc,.docx,.txt,.csv,.xls,.xlsx,.jpg,.jpeg,.png,.gif,.webp"
            @change="onFileInputChange"
            class="file-input-hidden"
          />

          <div
            class="input-wrapper"
            :class="{ 'input-wrapper-dragging': isDragOver }"
            @dragenter="onDragEnter"
            @dragover.prevent="onDragOver"
            @dragleave="onDragLeave"
            @drop.prevent="onDrop"
          >
            <!-- 文件上传错误显示 -->
            <div v-if="hasUploadErrors" class="upload-errors">
              <div
                v-for="error in fileUploadErrors"
                :key="error"
                class="upload-error-item"
              >
                {{ error }}
              </div>
            </div>

            <!-- 上传中的文件显示 -->
            <div v-if="uploadingFiles.length > 0" class="uploading-files">
              <div
                v-for="progress in uploadingFiles"
                :key="progress.fileId"
                class="uploading-file-item"
              >
                <div class="uploading-file-icon">
                  <div 
                    v-if="progress.status === 'uploading'"
                    class="upload-spinner"
                  ></div>
                  <svg 
                    v-else-if="progress.status === 'success'"
                    class="upload-success-icon"
                    viewBox="0 0 24 24" 
                    fill="none" 
                    stroke="currentColor"
                  >
                    <path 
                      stroke-linecap="round" 
                      stroke-linejoin="round" 
                      stroke-width="2" 
                      d="M5 13l4 4L19 7"
                    />
                  </svg>
                  <svg 
                    v-else
                    class="upload-error-icon"
                    viewBox="0 0 24 24" 
                    fill="none" 
                    stroke="currentColor"
                  >
                    <path 
                      stroke-linecap="round" 
                      stroke-linejoin="round" 
                      stroke-width="2" 
                      d="M6 18L18 6M6 6l12 12"
                    />
                  </svg>
                </div>
                <div class="uploading-file-details">
                  <div class="uploading-file-name">{{ progress.fileName }}</div>
                  <div class="uploading-file-status">
                    {{
                      progress.status === "uploading"
                        ? "上传中..."
                        : progress.status === "success"
                          ? "上传完成"
                          : "上传失败"
                    }}
                  </div>
                </div>
              </div>
            </div>


            <!-- 拖拽提示 -->
            <div
              v-if="isDragOver"
              class="drag-overlay"
            >
              <div class="drag-overlay-content">
                <Upload class="drag-overlay-icon" />
                <p class="drag-overlay-text">释放文件以上传</p>
              </div>
            </div>

            <!-- 消息输入框 -->
            <Textarea
              v-model="inputMessage"
              placeholder="请输入您的问题..."
              @keydown.enter="onEnter"
              @dragenter="onDragEnter"
              @dragover.prevent="onDragOver"
              @dragleave="onDragLeave"
              @drop.prevent.stop="onDrop"
              class="message-textarea"
              :disabled="isTyping"
            />

            <!-- 按钮容器 -->
            <div class="input-actions">
              <!-- 左侧容器：上传按钮和文件标签 -->
              <div class="left-actions">
                <!-- 文件上传按钮 -->
                <div class="upload-button-wrapper">
                  <Button
                    variant="ghost"
                    size="default"
                    @click="triggerFileUpload"
                    class="upload-button"
                    :disabled="isUploading"
                  >
                    <Upload v-if="isUploading" class="upload-icon-spinning" />
                    <Paperclip v-else class="icon-sm" />
                  </Button>

                  <!-- 提示框 -->
                  <div class="upload-button-tooltip">
                    <div class="upload-button-tooltip-text">
                      上传文件
                    </div>
                  </div>
                </div>

                <!-- 已上传文件标签显示 -->
                <div v-if="uploadedFiles.length > 0" class="uploaded-files-inline">
                  <div class="uploaded-files-list-inline">
                    <div
                      v-for="file in uploadedFiles"
                      :key="file.id"
                      class="uploaded-file-tag-inline"
                    >
                      <FileText class="icon-xs" />
                      <span class="uploaded-file-name">{{ file.name }}</span>
                      <button
                        @click="onRemoveFile(file.id)"
                        class="uploaded-file-remove"
                      >
                        <X class="icon-xxs" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <!-- 发送按钮 -->
              <Button
                v-if="!isTyping"
                @click="sendMessage(inputMessage)"
                :disabled="!inputMessage.trim()"
                class="send-button"
              >
                <Send class="icon-sm" />
              </Button>
              <Button
                v-else
                @click="pauseGenerating"
                class="send-button"
              >
                <Pause class="icon-sm" />
              </Button>
            </div>
          </div>
        </div>
      </div>
      <div class="input-hint">
        按 Enter 发送，Shift + Enter 换行
      </div>
    </div>

    <!-- 退出确认对话框 -->
    <ConfirmDialog
      v-model:visible="showLogoutConfirm"
      title="您确定要退出登录吗？"
      description="退出后您需要重新登录才能使用完整功能。"
      confirm-text="退出登录"
      cancel-text="取消"
      @confirm="confirmLogout"
      @cancel="cancelLogout"
    />

    <!-- 登录/注册对话框 -->
    <AuthDialog
      v-model:visible="showAuthDialog"
      :initial-mode="authDialogMode"
      @login="handleLogin"
      @register="handleRegister"
      @cancel="handleAuthCancel"
    />
  </div>
</template>

<script setup lang="ts">
import {
  login,
  register,
  type LoginForm,
  type RegisterForm,
} from "@/api/account";
import {
  // chat, // streaming path replaces direct usage for normal chat
  createNewSession,
  deleteSession,
  getSessionDetail,
  getUserSessions,
  ragChat,
  type ChatMessageOut,
  type ChatRequest,
  type ChatSessionDetail,
  type ChatSessionSimple,
  type CreateSessionResponse,
  type RAGChatRequest,
  streamChat,
  // type StreamHandlers,
} from "@/api/chat";
import Sidebar from "@/components/Sidebar.vue";
import { AuthDialog } from "@/components/ui/auth-dialog";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { MarkdownRenderer } from "@/components/ui/markdown";
import { Textarea } from "@/components/ui/textarea";
import { useFileUpload } from "@/composables/useFileUpload";
import {
  Bot,
  Calculator,
  FileText,
  HelpCircle,
  Paperclip,
  PieChart,
  Send,
  Pause,
  Sparkles,
  TrendingUp,
  Upload,
  X,
} from "lucide-vue-next";
import { onMounted, onBeforeUnmount, reactive, ref, watch } from "vue";

// 类型定义
interface Message {
  id: number;
  role: string;
  content: string;
  created_at: string;
  timestamp?: string; // 用于显示的格式化时间
}

interface ChatHistory {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

interface Suggestion {
  id: number;
  title: string;
  description: string;
  text: string;
  icon: any;
}

// 响应式数据
const isSidebarExpanded = ref(true);
const isLoggedIn = ref(false); // 登录状态基于sessionStorage中的token
const inputMessage = ref("");
const isTyping = ref(false);
// 用于强制 MarkdownRenderer 重新挂载的轻量 bump
const renderBump = ref(0);
const currentChatId = ref<number | null>(null);
const isLoadingMessages = ref(false);
const showLogoutConfirm = ref(false);
const showAuthDialog = ref(false);
  const authDialogMode = ref<"login" | "register">("login");
  const newlyCreatedChatId = ref<number | null>(null); // 跟踪新创建的会话，用于动画效果
  const titleUpdatedChatId = ref<number | null>(null); // 跟踪标题刚更新的会话，用于动画效果
  
// 用于取消/暂停当前AI回答
const currentAbortController = ref<AbortController | null>(null);

  // 文件上传相关
const fileInputRef = ref<HTMLInputElement | null>(null);
const {
  uploadedFiles,
  uploadingFiles,
  errors: fileUploadErrors,
  isUploading,
  hasUploadErrors,
  setSessionId,
  removeUploadedFile,
  clearUploadedFiles,
  handleFileInputChange,
  handleDropFiles,
  clearErrors: clearFileErrors,
} = useFileUpload();

// 检查登录状态
const checkLoginStatus = (): boolean => {
  try {
    const token = sessionStorage.getItem("token");
    return !!token && token.trim() !== "";
  } catch (error) {
    console.error("检查登录状态时出错:", error);
    return false;
  }
};

// 用户信息
const user = reactive({
  name: sessionStorage.getItem("name") || "",
  email: sessionStorage.getItem("email") || "",
});

// 工具函数：生成用户名缩写
const getUserInitials = (name: string): string => {
  if (!name) return "U";

  // 检查是否包含中文字符
  const hasChinese = /[\u4e00-\u9fa5]/.test(name);

  if (hasChinese) {
    // 中文：取第一个字符
    return name.charAt(0);
  } else {
    // 英文：取前两个字母并转大写
    return name.substring(0, 2).toUpperCase();
  }
};

// 工具函数：根据用户名生成随机背景色
const getUserAvatarColor = (name: string): string => {
  const colors = [
    "bg-gradient-to-br from-blue-500 to-blue-600",
    "bg-gradient-to-br from-green-500 to-green-600",
    "bg-gradient-to-br from-purple-500 to-purple-600",
    "bg-gradient-to-br from-pink-500 to-pink-600",
    "bg-gradient-to-br from-indigo-500 to-indigo-600",
    "bg-gradient-to-br from-orange-500 to-orange-600",
    "bg-gradient-to-br from-teal-500 to-teal-600",
    "bg-gradient-to-br from-cyan-500 to-cyan-600",
    "bg-gradient-to-br from-emerald-500 to-emerald-600",
    "bg-gradient-to-br from-violet-500 to-violet-600",
    "bg-gradient-to-br from-rose-500 to-rose-600",
    "bg-gradient-to-br from-amber-500 to-amber-600",
  ];

  // 根据用户名计算哈希值，确保同一用户名总是得到相同的颜色
  let hash = 0;
  for (let i = 0; i < name.length; i++) {
    const char = name.charCodeAt(i);
    hash = (hash << 5) - hash + char;
    hash = hash & hash; // 转为32位整数
  }

  return colors[Math.abs(hash) % colors.length];
};

// 工具函数：格式化消息时间显示
const formatMessageTime = (dateString: string): string => {
  try {
    const date = new Date(dateString);
    // 检查日期是否有效
    if (isNaN(date.getTime())) {
      return "无效时间";
    }

    // 格式化为 HH:MM
    return date.toLocaleTimeString("zh-CN", {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch (error) {
    console.error("时间格式化失败:", error);
    return "时间错误";
  }
};

// 聊天历史
const chatHistory = ref<ChatHistory[]>([]);

// 聊天消息
const messages = ref<Message[]>([]);

// 建议问题
const suggestions = ref<Suggestion[]>([
  {
    id: 1,
    title: "市场分析",
    description: "获取最新的市场趋势和投资机会",
    text: "请分析一下当前股市的整体趋势",
    icon: TrendingUp,
  },
  {
    id: 2,
    title: "投资组合",
    description: "优化您的投资配置和风险管理",
    text: "如何构建一个平衡的投资组合？",
    icon: PieChart,
  },
  {
    id: 3,
    title: "财务计算",
    description: "进行各种金融计算和评估",
    text: "计算年化收益率和复利增长",
    icon: Calculator,
  },
  {
    id: 4,
    title: "投资咨询",
    description: "获取专业的投资建议和策略",
    text: "新手应该如何开始投资？",
    icon: HelpCircle,
  },
]);

// 方法
const toggleSidebar = () => {
  isSidebarExpanded.value = !isSidebarExpanded.value;
};

// 获取用户历史记录
const loadUserSessions = async () => {
  try {
    const storedUserId = sessionStorage.getItem("user_id");
    if (!storedUserId) {
      console.warn("用户ID未找到，无法加载历史记录");
      return;
    }

    const userId = parseInt(storedUserId);
    const response = await getUserSessions(userId);

    // 转换 API 响应数据为本地 ChatHistory 格式
    chatHistory.value = response.data.sessions.map(
      (session: ChatSessionSimple) => ({
        id: session.id,
        title: session.title,
        created_at: session.created_at,
        updated_at: session.updated_at,
      })
    );

    console.log("历史记录加载成功:", chatHistory.value);
  } catch (error: any) {
    console.error("加载历史记录失败:", error);
    // 加载失败时保持空数组，不显示错误给用户
    chatHistory.value = [];
  }
};

const startNewChat = () => {
  // 检查是否已登录，未登录则显示登录对话框
  if (!requireLogin()) {
    return;
  }

  // 重要：同时清除currentChatId和文件上传的session_id，确保一致性
  currentChatId.value = null;
  setSessionId(null); // 🔥 立即同步清除文件上传的session_id

  messages.value = [];
  newlyCreatedChatId.value = null; // 清除之前的新创建会话标识

  // 清除文件上传相关状态
  clearUploadedFiles();
  clearFileErrors();
};

const openChat = async (chatId: number) => {
  // 检查是否已登录，未登录则显示登录对话框
  if (!requireLogin()) {
    return;
  }

  currentChatId.value = chatId;
  // 🔥 同步更新文件上传的session ID
  setSessionId(chatId);

  newlyCreatedChatId.value = null; // 清除新创建会话标识
  // 加载聊天记录
  await loadChatMessages(chatId);
};

const deleteChat = async (chatId: number) => {
  // 检查是否已登录，未登录则显示登录对话框
  if (!requireLogin()) {
    return;
  }

  // 🔥 乐观更新：立即从UI中移除，提升响应速度
  const chatIndex = chatHistory.value.findIndex(chat => chat.id === chatId);
  if (chatIndex === -1) {
    console.warn("要删除的聊天记录不存在");
    return;
  }

  // 保存被删除的会话，以便失败时恢复
  const deletedChat = { ...chatHistory.value[chatIndex] };
  
  // 立即从UI中移除（乐观更新）
  chatHistory.value.splice(chatIndex, 1);

  // 如果删除的是当前打开的聊天，立即清空消息列表
  const wasCurrentChat = currentChatId.value === chatId;
  if (wasCurrentChat) {
    currentChatId.value = null;
    messages.value = [];
    // 清除文件上传状态
    clearUploadedFiles();
    setSessionId(null);
  }

  try {
    // 从 sessionStorage 获取用户ID
    const storedUserId = sessionStorage.getItem("user_id");
    if (!storedUserId) {
      // 恢复被删除的会话
      chatHistory.value.splice(chatIndex, 0, deletedChat);
      if (wasCurrentChat) {
        currentChatId.value = chatId;
      }
      
      console.error("用户ID未找到，无法删除聊天记录");
      alert("删除失败：用户信息不完整");
      return;
    }

    const userId = parseInt(storedUserId);

    // 🔥 在后台调用删除API，不阻塞UI（不再需要 await loadUserSessions）
    await deleteSession(chatId, userId);

    console.log("聊天记录删除成功:", chatId);
    
    // 🔥 如果删除后历史记录为空（这是最后一条），自动开始新对话
    if (chatHistory.value.length === 0) {
      startNewChat();
    }
    
  } catch (error: any) {
    console.error("删除聊天记录失败:", error);

    // 🔥 删除失败，恢复被删除的会话（回滚）
    chatHistory.value.splice(chatIndex, 0, deletedChat);
    
    // 如果之前清空了当前会话，也恢复
    if (wasCurrentChat) {
      currentChatId.value = chatId;
      // 重新加载消息
      await loadChatMessages(chatId);
    }

    // 根据错误类型提供不同的用户反馈
    let errorMessage = "删除失败，请稍后重试";
    if (error.response?.status === 404) {
      errorMessage = "聊天记录不存在或已被删除";
    } else if (error.response?.status === 403) {
      errorMessage = "无权限删除此聊天记录";
    } else if (error.code === "NETWORK_ERROR") {
      errorMessage = "网络连接失败，请检查网络连接";
    }

    alert(errorMessage);
  }
};

const loadChatMessages = async (sessionId: number) => {
  try {
    isLoadingMessages.value = true;
    messages.value = []; // 清空当前消息

    const response = await getSessionDetail(sessionId);
    const sessionDetail: ChatSessionDetail = response.data;

    // 转换 API 数据为本地 Message 格式
    messages.value = sessionDetail.messages.map(
      (apiMessage: ChatMessageOut) => ({
        id: apiMessage.id,
        role: apiMessage.role,
        content: apiMessage.content,
        created_at: apiMessage.created_at,
        timestamp: formatMessageTime(apiMessage.created_at),
      })
    );

    console.log("聊天记录加载成功:", messages.value);
  } catch (error: any) {
    console.error("加载聊天记录失败:", error);
    messages.value = [];

    // 可以考虑显示错误提示给用户
    const errorMessage: Message = {
      id: Date.now(),
      role: "assistant",
      content: "抱歉，无法加载聊天记录。请稍后重试。",
      created_at: new Date().toISOString(),
      timestamp: new Date().toLocaleTimeString("zh-CN", {
        hour: "2-digit",
        minute: "2-digit",
      }),
    };
    messages.value = [errorMessage];
  } finally {
    isLoadingMessages.value = false;
  }
};

const sendMessage = async (content: string) => {
  if (!content.trim()) return;

  // 检查是否已登录，未登录则显示登录对话框
  if (!requireLogin()) {
    return;
  }

  // 取消上一个未完成的请求（如果存在）
  if (currentAbortController.value) {
    currentAbortController.value.abort();
    currentAbortController.value = null;
  }
  currentAbortController.value = new AbortController();

  const now = new Date();
  const userMessage: Message = {
    id: Date.now(),
    role: "user",
    content: content.trim(),
    created_at: now.toISOString(),
    timestamp: now.toLocaleTimeString("zh-CN", {
      hour: "2-digit",
      minute: "2-digit",
    }),
  };

  messages.value.push(userMessage);
  inputMessage.value = "";

  // 调用真实的chat API
  isTyping.value = true;

  try {
    // 从sessionStorage获取user_id
    const storedUserId = sessionStorage.getItem("user_id");
    // console.log(storedUserId);
    const userId = storedUserId ? parseInt(storedUserId) : 0;

    // 检查是否有上传的文档
    const hasDocuments = uploadedFiles.value.length > 0;

  let response: any;
  let usedStreaming = false;

    if (hasDocuments) {
      // 有文档时暂用原RAG一次性接口
      const ragRequest: RAGChatRequest = {
        user_id: userId,
        message: content.trim(),
        session_id: currentChatId.value || null,
        use_documents: true,
      };
      response = await ragChat(ragRequest, currentAbortController.value!.signal);
    } else {
      // 普通聊天改为流式
      const chatRequest: ChatRequest = {
        user_id: userId,
        message: content.trim(),
        session_id: currentChatId.value || null,
      };

      // 不再预先插入助手消息，避免与“请稍后”指示器产生双头像
      let assistantMsgId: number | null = null;
      let streamedTitle: string | undefined;
      let historyHandledStreaming = false;

      let firstChunkArrived = false;
      const full = await streamChat(chatRequest, {
        signal: currentAbortController.value!.signal,
        onMeta(meta) {
          if (meta?.session_id && !currentChatId.value) {
            currentChatId.value = meta.session_id;
            setSessionId(meta.session_id);
            // 在历史中插入占位项，立即可见
            if (!chatHistory.value.some(c => c.id === meta.session_id)) {
              const nowStr = new Date().toISOString();
              const placeholder: ChatHistory = {
                id: meta.session_id,
                title: "新对话",
                created_at: nowStr,
                updated_at: nowStr,
              };
              chatHistory.value.unshift(placeholder);
              newlyCreatedChatId.value = meta.session_id;
              historyHandledStreaming = true;
            }
          }
          if (meta?.title) {
            streamedTitle = meta.title;
            // 更新左侧历史标题
            const idx = chatHistory.value.findIndex(c => c.id === currentChatId.value);
            if (idx !== -1) {
              const old = chatHistory.value[idx].title;
              if (streamedTitle && old !== streamedTitle) {
                chatHistory.value[idx].title = streamedTitle as string;
                chatHistory.value[idx].updated_at = new Date().toISOString();
                titleUpdatedChatId.value = chatHistory.value[idx].id;
                setTimeout(() => { titleUpdatedChatId.value = null; }, 2000);
              }
            }
          }
        },
        onChunk(chunk) {
          if (!firstChunkArrived) {
            firstChunkArrived = true;
            if (isTyping.value) isTyping.value = false; // 关闭“请稍后”
          }
          if (assistantMsgId === null) {
            // 第一个增量到达时创建助手消息，避免空消息
            assistantMsgId = Date.now() + 1;
            const t = new Date();
            messages.value.push({
              id: assistantMsgId,
              role: "assistant",
              content: chunk,
              created_at: t.toISOString(),
              timestamp: t.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" }),
            });
            renderBump.value++;
          } else {
            const idx = messages.value.findIndex(m => m.id === assistantMsgId);
            if (idx !== -1) {
              // 逐步追加 chunk；当遇到换行或 Markdown 触发符号时进行一次轻量 bump
              messages.value[idx].content += chunk;
              if (/\n|\r|\* |\- |\d+\.\s|\`|\#/.test(chunk)) {
                renderBump.value++;
              }
            }
          }
        },
      });

      // 伪造一个与 axios 一致的数据结构，复用后续逻辑
      response = { data: { response: full, session_id: currentChatId.value, title: streamedTitle, _historyHandled: historyHandledStreaming } };
      usedStreaming = true;
    }

    // 检查是否是新对话
    const isNewChat = !currentChatId.value;

    // 🔥 无论是否为新对话，都要确保session_id同步
    if (response.data.session_id) {
      // 更新当前会话ID（可能是新创建的，也可能是现有的）
      currentChatId.value = response.data.session_id;
      // 同步更新文件上传的session ID，确保一致性
      setSessionId(response.data.session_id);
    }

    if (!response.data._historyHandled && isNewChat) {
      newlyCreatedChatId.value = response.data.session_id; // 设置新创建的会话ID用于动画

      // 立即将新会话添加到历史记录中
      if (response.data.title) {
        const newChatHistory: ChatHistory = {
          id: response.data.session_id,
          title: response.data.title,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        };

        // 将新会话添加到历史记录顶部
        chatHistory.value.unshift(newChatHistory);

        // 设置动画延迟后清除新创建标识
        setTimeout(() => {
          newlyCreatedChatId.value = null;
        }, 4000); // 4秒后移除动画效果（滑入动画0.5s + 脉冲动画3.5s）
      }
    } else if (!response.data._historyHandled) {
      // 不是新对话，但如果返回了标题（标题更新），更新历史记录中的标题
      if (response.data.title) {
        const chatIndex = chatHistory.value.findIndex(
          chat => chat.id === currentChatId.value
        );
        if (chatIndex !== -1) {
          const oldTitle = chatHistory.value[chatIndex].title;
          // 只有标题确实改变了才更新和触发动画
          if (oldTitle !== response.data.title) {
            chatHistory.value[chatIndex].title = response.data.title;
            chatHistory.value[chatIndex].updated_at = new Date().toISOString();
            
            // 触发标题更新动画
            titleUpdatedChatId.value = currentChatId.value;
            setTimeout(() => {
              titleUpdatedChatId.value = null;
            }, 2000); // 2秒后移除动画效果
          }
        }
      }
    }

    // 非流式(RAG)路径才需要一次性追加助手消息；流式路径已实时插入
    if (hasDocuments) {
      const assistantNow2 = new Date();
      const assistantMessage2: Message = {
        id: Date.now() + 1,
        role: "assistant",
        content: response.data.response || "抱歉，我暂时无法回复您的问题。",
        created_at: assistantNow2.toISOString(),
        timestamp: assistantNow2.toLocaleTimeString("zh-CN", {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      messages.value.push(assistantMessage2);
    }

    // 流式路径：在完成后，用后端持久化的数据刷新当前聊天记录，确保无重复并完全渲染
    if (usedStreaming && currentChatId.value) {
      try {
        await loadChatMessages(currentChatId.value);
        // 同步刷新左侧会话列表（更新时间/标题等）
        await loadUserSessions();
      } catch (e) {
        console.warn("刷新聊天记录失败（流式完成后）", e);
      }
    }

    // 如果没有接收到标题，仍然调用完整的会话列表更新作为备用
    if (isNewChat && !response.data.title) {
      try {
        await loadUserSessions();
        console.log("新对话创建后，历史记录已更新（备用方式）");
      } catch (error) {
        console.error("更新历史记录失败:", error);
      }
    }
  } catch (error: any) {
    if (error?.name === 'CanceledError' || error?.code === 'ERR_CANCELED') {
      // 用户主动暂停
      const stoppedNow = new Date();
      const stoppedMessage: Message = {
        id: Date.now() + 1,
        role: "assistant",
        content: "*已暂停*",
        created_at: stoppedNow.toISOString(),
        timestamp: stoppedNow.toLocaleTimeString("zh-CN", {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      messages.value.push(stoppedMessage);
    } else {
      console.error("发送消息失败:", error);

    // 显示错误消息
    const errorNow = new Date();
    const errorMessage: Message = {
      id: Date.now() + 1,
      role: "assistant",
      content: "抱歉，发送消息失败。请检查网络连接后重试。",
      created_at: errorNow.toISOString(),
      timestamp: errorNow.toLocaleTimeString("zh-CN", {
        hour: "2-digit",
        minute: "2-digit",
      }),
    };
    messages.value.push(errorMessage);
    }
  } finally {
    isTyping.value = false;
    currentAbortController.value = null;
  }
};

// 暂停当前生成
const pauseGenerating = () => {
  if (currentAbortController.value) {
    currentAbortController.value.abort();
  }
};

// 图示方案：在回车触发发送前，先判断是否在输入法合成阶段
function onEnter(e: KeyboardEvent) {
  // IME 合成中不发送
  if (e.isComposing || (e as any).key === 'Process') return;
  // 兜底：部分浏览器在合成时给出 keyCode 229
  if (((e as any).keyCode as number) === 229) return;
  // Shift + Enter 换行，不发送
  if (e.shiftKey) return;

  e.preventDefault();
  sendMessage(inputMessage.value);
}

const triggerFileUpload = () => {
  // 检查是否已登录，未登录则显示登录对话框
  if (!requireLogin()) {
    return;
  }

  // 触发文件选择对话框
  if (fileInputRef.value) {
    fileInputRef.value.click();
  }
};

const onFileInputChange = async (event: Event) => {
  await handleFileInputChange(event, createSessionForFileUpload);
  // 清空input值，允许重复选择同一文件
  if (fileInputRef.value) {
    fileInputRef.value.value = "";
  }
};

const onRemoveFile = async (fileId: string) => {
  await removeUploadedFile(fileId);
};

// 创建新会话的回调函数
const createSessionForFileUpload = async (): Promise<
  string | number | null
> => {
  try {
    const storedUserId = sessionStorage.getItem("user_id");
    if (!storedUserId) {
      throw new Error("用户ID未找到，无法创建会话");
    }

    const userId = parseInt(storedUserId);
    const response = await createNewSession(userId);
    const sessionData: CreateSessionResponse = response.data;

    // 🔥 重要：同步更新两个session_id，确保一致性
    currentChatId.value = sessionData.session_id;
    setSessionId(sessionData.session_id);

    // 添加到历史记录
    const newChatHistory: ChatHistory = {
      id: sessionData.session_id,
      title: "新对话",
      created_at: sessionData.created_at,
      updated_at: sessionData.created_at,
    };
    chatHistory.value.unshift(newChatHistory);

    console.log(`创建新会话用于文件上传: ${sessionData.session_id}`);
    return sessionData.session_id;
  } catch (error: any) {
    console.error("创建会话失败:", error);
    throw new Error(error.message || "创建会话失败");
  }
};

// 拖拽上传相关（使用计数器消除子元素触发的闪烁）
const isDragOver = ref(false);
const dragCounter = ref(0);

const isFileDrag = (event: DragEvent) => {
  const types = event.dataTransfer?.types;
  return !!types && Array.from(types).includes('Files');
};

const onDragEnter = (event: DragEvent) => {
  if (!isFileDrag(event)) return;
  dragCounter.value += 1;
  isDragOver.value = true;
};

const onDragOver = (event: DragEvent) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  isDragOver.value = true;
};

const onDragLeave = (event: DragEvent) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  dragCounter.value = Math.max(0, dragCounter.value - 1);
  if (dragCounter.value === 0) {
    isDragOver.value = false;
  }
};

const onDrop = async (event: DragEvent) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  dragCounter.value = 0;
  isDragOver.value = false;

  if (!requireLogin()) {
    return;
  }

  if (event.dataTransfer?.files) {
    await handleDropFiles(event.dataTransfer.files, createSessionForFileUpload);
  }
};

const showLogin = () => {
  authDialogMode.value = "login";
  showAuthDialog.value = true;
};

const showRegister = () => {
  authDialogMode.value = "register";
  showAuthDialog.value = true;
};

const logout = () => {
  showLogoutConfirm.value = true;
};

const confirmLogout = () => {
  try {
    // 清除所有用户相关数据
    sessionStorage.removeItem("token");
    sessionStorage.removeItem("user_id");
    sessionStorage.removeItem("name");
    sessionStorage.removeItem("email");

    // 清除文件上传相关状态
    clearUploadedFiles();
    clearFileErrors();
    // 清空历史记录
    chatHistory.value = [];
    // 清空当前聊天
    messages.value = [];
    currentChatId.value = null;
    newlyCreatedChatId.value = null; // 清除新创建会话标识
    // 更新登录状态
    isLoggedIn.value = checkLoginStatus();
    showLogoutConfirm.value = false;
  } catch (error) {
    console.error("退出登录时清除数据失败:", error);
    isLoggedIn.value = false;
    showLogoutConfirm.value = false;
  }
};

const cancelLogout = () => {
  showLogoutConfirm.value = false;
};

// 处理登录
const handleLogin = async (loginData: { email: string; password: string }) => {
  try {
    console.log("登录数据:", loginData);

    // 调用 account.ts 中的 login API
    const loginForm: LoginForm = {
      email: loginData.email,
      password: loginData.password,
    };

    const response = await login(loginForm);

    // 从响应中获取token（假设API返回包含token）
    const token = response.data.token || "mock-jwt-token-" + Date.now();
    sessionStorage.setItem("token", token);

    // 更新用户信息（从API响应获取，如果没有则使用邮箱前缀）
    user.name =
      response.data.user?.name || loginData.email.split("@")[0] || "用户";
    user.email = response.data.user?.email || loginData.email;

    sessionStorage.setItem("name", user.name);
    sessionStorage.setItem("email", user.email);
    sessionStorage.setItem("user_id", response.data.account_id);

    // 更新登录状态
    isLoggedIn.value = true;

    // 加载用户历史记录
    await loadUserSessions();

    console.log("登录成功");
  } catch (error: any) {
    console.error("登录失败:", error);

    // 根据错误类型提供更详细的反馈
    let errorMessage = "登录失败，请稍后重试";
    if (error.response?.status === 401) {
      errorMessage = "邮箱或密码错误，请检查后重试";
    } else if (error.response?.status === 400) {
      errorMessage = "请求格式错误，请检查输入信息";
    } else if (error.code === "NETWORK_ERROR") {
      errorMessage = "网络连接失败，请检查网络连接";
    }

    alert(errorMessage);
  }
};

// 处理注册
const handleRegister = async (registerData: {
  username: string;
  email: string;
  password: string;
  confirmPassword: string;
}) => {
  try {
    console.log("注册数据:", registerData);

    // 调用 account.ts 中的 register API
    const registerForm: RegisterForm = {
      username: registerData.username,
      email: registerData.email,
      password: registerData.password,
    };

    await register(registerForm);

    // 注册成功，关闭注册对话框并跳转到登录界面
    showAuthDialog.value = false;

    // 显示成功提示
    alert("注册成功！请使用您的账号登录。");

    // 跳转到登录界面
    setTimeout(() => {
      authDialogMode.value = "login";
      showAuthDialog.value = true;
    }, 100);

    console.log("注册成功");
  } catch (error: any) {
    console.error("注册失败:", error);

    // 根据错误类型提供更详细的反馈
    let errorMessage = "注册失败，请稍后重试";
    if (error.response?.status === 400) {
      errorMessage = "注册信息格式错误，请检查输入信息";
    } else if (error.response?.status === 409) {
      errorMessage = "该邮箱已被注册，请使用其他邮箱";
    } else if (error.code === "NETWORK_ERROR") {
      errorMessage = "网络连接失败，请检查网络连接";
    }

    alert(errorMessage);
  }
};

// 取消认证对话框
const handleAuthCancel = () => {
  showAuthDialog.value = false;
};

// 检查是否需要登录
const requireLogin = (): boolean => {
  if (!isLoggedIn.value) {
    showLogin();
    return false;
  }
  return true;
};

// 监听当前会话ID变化，同步到文件上传composable
watch(
  currentChatId,
  (newSessionId) => {
    if (newSessionId) {
      setSessionId(newSessionId);
    }
  },
  { immediate: true }
);

// 组件挂载
onMounted(async () => {
  // 初始化时检查登录状态
  isLoggedIn.value = checkLoginStatus();

  // 如果已登录，加载历史记录
  if (isLoggedIn.value) {
    await loadUserSessions();
  } else {
    // 如果未登录，默认显示登录对话框
    showLogin();
  }

  // 阻止窗口级默认拖放行为（避免打开文件或将路径插入输入框）
  const handleWindowDragOver = (e: DragEvent) => {
    if (isFileDrag(e)) {
      e.preventDefault();
    }
  };
  const handleWindowDrop = (e: DragEvent) => {
    if (isFileDrag(e)) {
      e.preventDefault();
    }
  };
  window.addEventListener('dragover', handleWindowDragOver);
  window.addEventListener('drop', handleWindowDrop);

  // 在卸载时清理监听器
  (onMounted as any)._fs_cleanup = () => {
    window.removeEventListener('dragover', handleWindowDragOver);
    window.removeEventListener('drop', handleWindowDrop);
  };
});

onBeforeUnmount(() => {
  // 清理全局事件监听
  const cleanup = (onMounted as any)._fs_cleanup;
  if (cleanup) cleanup();
});
</script>

<style scoped>
/* 容器布局 */
.homepage-container {
  display: flex;
  height: 100vh;
  background-color: hsl(var(--background));
  padding-left: 0.5rem;
  padding-top: 0.5rem;
  gap: 0.5rem;
  overflow: hidden;
}

/* 主内容区域 */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  background-color: hsl(var(--card));
  position: relative;
}

/* 聊天区域 */
.chat-area {
  flex: 1;
  overflow-y: auto;
  padding: 5rem 1.5rem 11rem 1.5rem;
  padding-right: 2.5rem;
}

.chat-area-empty {
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 空状态 */
.empty-state {
  text-align: center;
  max-width: 42rem;
  margin: 0 auto;
}

.empty-state-content {
  margin-bottom: 2rem;
}

.welcome-icon {
  width: 5rem;
  height: 5rem;
  background: linear-gradient(to bottom right, hsl(var(--primary) / 0.2), hsl(var(--primary) / 0.1));
  border-radius: 1.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 1.5rem auto;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.welcome-title {
  font-size: 2.25rem;
  font-weight: 700;
  margin-bottom: 0.75rem;
  background: linear-gradient(to right, hsl(var(--primary)), hsl(var(--primary) / 0.8));
  -webkit-background-clip: text;
  background-clip: text;
  letter-spacing: -0.02em;
  line-height: 1.15;
}

.welcome-subtitle {
  color: hsl(var(--muted-foreground));
  margin-bottom: 2.5rem;
  font-size: 1.125rem;
  line-height: 1.75;
  font-weight: 500;
  max-width: 34rem;
  margin-left: auto;
  margin-right: auto;
  text-wrap: balance;
  word-break: keep-all;
}

/* 建议卡片 */
.suggestions-grid {
  display: grid;
  grid-template-columns: repeat(1, minmax(0, 1fr));
  gap: 1.5rem;
  margin-bottom: 2rem;
}

@media (min-width: 768px) {
  .suggestions-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.suggestion-card {
  padding: 1.5rem;
  border: none;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  transition: all 0.3s;
  border-radius: 1.5rem;
  background: linear-gradient(to bottom right, hsl(var(--card)), hsl(var(--card) / 0.5));
}

.suggestion-card:hover {
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  background: linear-gradient(to bottom right, hsl(var(--accent) / 0.2), hsl(var(--accent) / 0.1));
}

.suggestion-content {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
}

.suggestion-icon {
  width: 3rem;
  height: 3rem;
  background: linear-gradient(to bottom right, hsl(var(--primary) / 0.2), hsl(var(--primary) / 0.1));
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
}

.suggestion-text {
  flex: 1;
}

.suggestion-title {
  font-weight: 600;
  margin-bottom: 0.5rem;
  font-size: 1rem;
}

.suggestion-description {
  font-size: 0.875rem;
  color: hsl(var(--muted-foreground));
  line-height: 1.625;
}

/* 消息容器 */
.messages-container {
  max-width: 56rem;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

/* 加载指示器 */
.loading-indicator {
  display: flex;
  justify-content: center;
  padding: 2rem 0;
}

.loading-content {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.spinner {
  width: 1.5rem;
  height: 1.5rem;
  border: 2px solid hsl(var(--primary));
  border-top-color: transparent;
  border-radius: 9999px;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.loading-text {
  color: hsl(var(--muted-foreground));
  font-weight: 500;
}

/* 消息包装器 */
.message-wrapper {
  display: flex;
  gap: 1rem;
  justify-content: flex-start;
}

.message-wrapper-user {
  justify-content: flex-end;
}

.message-avatar {
  flex-shrink: 0;
}

.assistant-avatar {
  width: 2.5rem;
  height: 2.5rem;
  background: linear-gradient(to bottom right, hsl(var(--primary)), hsl(var(--primary) / 0.8));
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}

.message-bubble {
  border-radius: 1.5rem;
  padding: 1rem;
}

.message-bubble-user {
  max-width: 70%;
  background: linear-gradient(to bottom right, hsl(var(--primary)), hsl(var(--primary) / 0.9));
  color: hsl(var(--primary-foreground));
}

.message-bubble-assistant {
  max-width: 85%;
  background: linear-gradient(to bottom right, hsl(var(--accent) / 0.5), hsl(var(--accent) / 0.3));
}

.message-content {
  line-height: 1.625;
}

.message-timestamp {
  font-size: 0.75rem;
  opacity: 0.7;
  margin-top: 0.75rem;
}

.user-message-avatar {
  width: 2.5rem;
  height: 2.5rem;
  box-shadow: 0 0 0 2px hsl(var(--primary) / 0.2);
}

.user-avatar-fallback {
  color: white;
  font-weight: 700;
}

/* 输入指示器 */
.typing-indicator {
  display: flex;
  gap: 1rem;
}

.typing-avatar {
  width: 2.5rem;
  height: 2.5rem;
  background: linear-gradient(to bottom right, hsl(var(--primary)), hsl(var(--primary) / 0.8));
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}

.typing-bubble {
  background: linear-gradient(135deg, hsl(var(--accent) / 0.6), hsl(var(--primary) / 0.3));
  background-size: 200% 200%;
  border-radius: 1.5rem;
  padding: 1rem 1.5rem;
  animation: gradientFlow 3s ease infinite, bubblePulse 2s ease-in-out infinite;
  box-shadow: 0 4px 20px hsl(var(--primary) / 0.3);
}

.typing-content {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.loading-spinner {
  position: relative;
  width: 1.5rem;
  height: 1.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
}

.spinner-ring {
  width: 100%;
  height: 100%;
  border: 2.5px solid rgba(50, 50, 50, 0.15);
  border-top-color: rgb(50, 50, 50);
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

@keyframes gradientFlow {
  0%, 100% {
    background-position: 0% 50%;
  }
  50% {
    background-position: 100% 50%;
  }
}

@keyframes bubblePulse {
  0%, 100% {
    transform: scale(1);
    box-shadow: 0 4px 20px hsl(var(--primary) / 0.3);
  }
  50% {
    transform: scale(1.05);
    box-shadow: 0 6px 30px hsl(var(--primary) / 0.5);
  }
}

@keyframes float {
  0%, 100% {
    transform: translateY(0);
    opacity: 1;
  }
  50% {
    transform: translateY(-0.2rem);
    opacity: 0.7;
  }
}

.typing-text-wrapper {
  display: flex;
  align-items: center;
  gap: 0.1rem;
}

.typing-text {
  font-size: 0.875rem;
  color: hsl(var(--foreground));
  font-weight: 400;
}

.typing-dots {
  display: flex;
  align-items: center;
  gap: 0.05rem;
}

.typing-dots .dot {
  font-size: 0.875rem;
  font-weight: 400;
  color: hsl(var(--foreground));
  animation: float 1.4s ease-in-out infinite;
}

.typing-dots .dot:nth-child(1) {
  animation-delay: 0s;
}

.typing-dots .dot:nth-child(2) {
  animation-delay: 0.2s;
}

.typing-dots .dot:nth-child(3) {
  animation-delay: 0.4s;
}

/* 输入区域 */
.input-area {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  padding-bottom: 0.5rem;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  z-index: 50;
}

.input-container {
  max-width: 61.25rem;
  margin: 0 auto;
  padding: 1.5rem 1.5rem 0.5rem 1.5rem;
}

.file-input-hidden {
  display: none;
}

.input-wrapper {
  position: relative;
  padding: 1rem;
  background-color: white;
  border-radius: 1.5rem;
}

.input-wrapper-dragging {
  border: 2px dashed hsl(var(--primary));
  background-color: hsl(var(--primary) / 0.05);
}

/* 文件上传错误 */
.upload-errors {
  margin-bottom: 0.75rem;
}

.upload-error-item {
  font-size: 0.875rem;
  color: rgb(220, 38, 38);
  background-color: rgb(254, 242, 242);
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  margin-bottom: 0.5rem;
}

/* 上传中的文件 */
.uploading-files {
  margin-bottom: 0.75rem;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.uploading-file-item {
  display: inline-flex;
  align-items: center;
  gap: 0.75rem;
  background-color: rgb(249, 250, 251);
  padding: 0.75rem;
  border-radius: 0.75rem;
  margin-bottom: 0.5rem;
  min-width: 16rem;
  width: fit-content;
  max-width: 100%;
}

.uploading-file-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  flex-shrink: 0;
}

.upload-spinner {
  width: 1.5rem;
  height: 1.5rem;
  border: 2px solid rgb(229, 231, 235);
  border-top-color: hsl(var(--primary));
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.upload-success-icon {
  width: 1.5rem;
  height: 1.5rem;
  color: rgb(34, 197, 94);
}

.upload-error-icon {
  width: 1.5rem;
  height: 1.5rem;
  color: rgb(239, 68, 68);
}

.uploading-file-details {
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
}

.uploading-file-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: rgb(17, 24, 39);
  white-space: nowrap;
}

.uploading-file-status {
  font-size: 0.75rem;
  color: rgb(107, 114, 128);
}

/* 已上传文件 */
.uploaded-files {
  margin-bottom: 0.75rem;
}

.uploaded-files-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.uploaded-file-tag {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background-color: hsl(var(--primary) / 0.1);
  color: hsl(var(--primary));
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.875rem;
  transition: background-color 0.2s;
}

.uploaded-file-tag:hover {
  background-color: hsl(var(--primary) / 0.2);
}

/* 内联已上传文件样式 */
.uploaded-files-inline {
  display: flex;
  align-items: center;
  max-width: calc(100vw - 12rem); /* 为按钮和边距留出空间 */
  overflow-x: auto;
}

.uploaded-files-list-inline {
  display: flex;
  flex-wrap: nowrap;
  gap: 0.5rem;
  align-items: center;
  overflow-x: auto;
  scrollbar-width: none; /* Firefox */
  -ms-overflow-style: none; /* IE 10+ */
}

.uploaded-files-list-inline::-webkit-scrollbar {
  display: none; /* Chrome, Safari, Opera */
}

.uploaded-file-tag-inline {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background-color: hsl(var(--primary) / 0.1);
  color: hsl(var(--primary));
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.75rem;
  transition: background-color 0.2s;
  white-space: nowrap;
  flex-shrink: 0;
}

.uploaded-file-tag-inline:hover {
  background-color: hsl(var(--primary) / 0.2);
}

.uploaded-file-name {
  max-width: 8rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.uploaded-file-remove {
  opacity: 0;
  background-color: transparent;
  border: none;
  cursor: pointer;
  padding: 0.25rem;
  border-radius: 9999px;
  transition: all 0.2s;
}

.uploaded-file-tag:hover .uploaded-file-remove,
.uploaded-file-tag-inline:hover .uploaded-file-remove {
  opacity: 1;
}

.uploaded-file-remove:hover {
  background-color: hsl(var(--primary) / 0.3);
}

/* 拖拽覆盖层 */
.drag-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: hsl(var(--primary) / 0.1);
  border-radius: 1.5rem;
}

.drag-overlay-content {
  text-align: center;
}

.drag-overlay-icon {
  height: 2rem;
  width: 2rem;
  color: hsl(var(--primary));
  margin: 0 auto 0.5rem auto;
}

.drag-overlay-text {
  color: hsl(var(--primary));
  font-weight: 500;
}

/* 消息输入框 */
.message-textarea {
  min-height: 5.625rem;
  max-height: 12.5rem;
  overflow-y: auto;
  width: 100%;
  resize: none;
  border-radius: 1.5rem;
  background-color: white;
  transition: all 0.2s;
  padding-right: 4rem;
  padding-left: 1rem;
  padding-top: 1rem;
  padding-bottom: 4rem;
}

.message-textarea:focus {
  background-color: white;
  outline: none;
  box-shadow: none;
}

.message-textarea:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 输入操作按钮 */
.input-actions {
  position: absolute;
  bottom: 1.5rem;
  left: 1.5rem;
  right: 1.5rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}

/* 左侧容器 */
.left-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex: 1;
}

.upload-button-wrapper {
  position: relative;
}

.upload-button {
  border-radius: 9999px;
  background-color: hsl(var(--accent) / 0.3);
  transition: all 0.2s;
  height: 2.5rem;
  width: 2.5rem;
}

.upload-button:hover {
  background-color: hsl(var(--accent) / 0.5);
  transform: scale(1.1);
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}

.upload-button:active {
  transform: scale(0.95);
}

.upload-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.upload-icon-spinning {
  height: 1.25rem;
  width: 1.25rem;
  animation: spin 1s linear infinite;
}

.upload-button-tooltip {
  position: absolute;
  top: 100%;
  left: 50%;
  transform: translateX(-50%);
  margin-top: 0.5rem;
  opacity: 0;
  transition: opacity 0.2s;
  pointer-events: none;
}

.upload-button-wrapper:hover .upload-button-tooltip {
  opacity: 1;
}

.upload-button-tooltip-text {
  background-color: rgb(17, 24, 39);
  color: white;
  font-size: 0.75rem;
  border-radius: 1rem;
  padding: 0.25rem 0.75rem;
  white-space: nowrap;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.send-button {
  border-radius: 9999px;
  background: linear-gradient(to right, hsl(var(--primary)), hsl(var(--primary) / 0.9));
  transition: all 0.2s;
  height: 2.5rem;
  width: 2.5rem;
}

.send-button:hover {
  background: linear-gradient(to right, hsl(var(--primary) / 0.9), hsl(var(--primary) / 0.8));
  transform: scale(1.1);
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}

.send-button:active {
  transform: scale(0.95);
}

.send-button:disabled {
  opacity: 0.5;
  transform: scale(1);
}

/* 输入提示 */
.input-hint {
  font-size: 0.75rem;
  color: rgb(107, 114, 128);
  padding-bottom: 0.5rem;
  text-align: center;
  position: relative;
  z-index: 50;
}

/* 图标大小 */
.icon-xxs {
  height: 0.75rem;
  width: 0.75rem;
}

.icon-xs {
  height: 1rem;
  width: 1rem;
}

.icon-sm {
  height: 1.25rem;
  width: 1.25rem;
  color: hsl(var(--primary-foreground));
}

.icon-md {
  height: 1.5rem;
  width: 1.5rem;
  color: hsl(var(--primary));
}

.icon-lg {
  height: 2.5rem;
  width: 2.5rem;
  color: hsl(var(--primary));
}

</style>
