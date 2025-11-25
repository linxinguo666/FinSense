<template>
  <div
    class="sidebar"
    :class="{ 'sidebar-expanded': isSidebarExpanded, 'sidebar-collapsed': !isSidebarExpanded }"
  >
    <!-- 顶部Logo区域 -->
    <SidebarHeader
      :is-expanded="isSidebarExpanded"
      @toggle="$emit('toggle')"
      @new-chat="$emit('new-chat')"
    />

    <!-- 新对话按钮（展开状态） -->
    <div v-if="isSidebarExpanded" class="new-chat-section">
      <Button
        @click="$emit('new-chat')"
        class="new-chat-btn-expanded"
      >
        <Plus class="icon-xs" />
        <span class="btn-text">新对话</span>
      </Button>
    </div>

    <!-- 历史记录（仅在展开状态显示） -->
    <div
      v-if="isSidebarExpanded"
      class="history-section"
    >
      <div class="history-list">
        <h3 class="history-title">历史记录</h3>
        <SidebarHistoryItem
          v-for="chat in chatHistory"
          :key="chat.id"
          :title="chat.title"
          :updated-at="chat.updated_at"
          :is-active="currentChatId === chat.id"
          :is-newly-created="newlyCreatedChatId === chat.id"
          :is-title-updated="titleUpdatedChatId === chat.id"
          @click="$emit('open-chat', chat.id)"
          @delete="$emit('delete-chat', chat.id)"
        />
      </div>
    </div>

    <!-- 底部用户区域 -->
    <SidebarUserSection
      :is-expanded="isSidebarExpanded"
      :is-logged-in="isLoggedIn"
      :user="user"
      @logout="$emit('logout')"
      @show-login="$emit('show-login')"
      @show-register="$emit('show-register')"
    />
  </div>
</template>

<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-vue-next";
import {
  SidebarHeader,
  SidebarHistoryItem,
  SidebarUserSection,
} from "./sidebar";

// 类型定义
interface ChatHistory {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

interface User {
  name: string;
  email: string;
}

// Props
interface Props {
  isSidebarExpanded: boolean;
  isLoggedIn: boolean;
  user: User;
  chatHistory: ChatHistory[];
  currentChatId: number | null;
  newlyCreatedChatId: number | null;
  titleUpdatedChatId: number | null;
}

defineProps<Props>();

// Emits
defineEmits<{
  toggle: [];
  "new-chat": [];
  "open-chat": [chatId: number];
  "delete-chat": [chatId: number];
  logout: [];
  "show-login": [];
  "show-register": [];
}>();
</script>

<style scoped>
/* 侧边栏 */
.sidebar {
  transition: all 0.3s ease-in-out;
  background-color: hsl(var(--card));
  border-radius: 1rem;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  display: flex;
  flex-direction: column;
}

.sidebar-expanded {
  width: 17.5rem;
}

.sidebar-collapsed {
  width: 4rem;
}

/* 新对话按钮 */
.new-chat-section {
  padding: 0 1rem 0.5rem 1rem;
}

.new-chat-btn-expanded {
  width: 100%;
  justify-content: flex-start;
  border-radius: 9999px;
  background: linear-gradient(to right, hsl(var(--primary)), hsl(var(--primary) / 0.9));
  transition: all 0.2s;
}

.new-chat-btn-expanded:hover {
  background: linear-gradient(to right, hsl(var(--primary) / 0.9), hsl(var(--primary) / 0.8));
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  transform: scale(1.02);
}

.new-chat-btn-expanded:active {
  transform: scale(0.98);
}

.btn-text {
  margin-left: 0.5rem;
  font-weight: 500;
}

/* 历史记录 */
.history-section {
  flex: 1;
  padding: 0.5rem 1rem 0 1rem;
  overflow-y: auto;
  min-height: 0;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.history-title {
  font-size: 0.875rem;
  font-weight: 500;
  color: hsl(var(--muted-foreground));
  margin-bottom: 0.75rem;
  padding: 0 0.5rem;
}

/* 图标大小 */
.icon-xs {
  height: 1rem;
  width: 1rem;
}
</style>

