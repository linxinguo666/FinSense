<template>
  <div class="sidebar-header">
    <div
      v-if="isExpanded"
      class="sidebar-header-expanded"
    >
      <div class="logo-section">
        <div class="logo-icon">
          <span class="logo-text">F</span>
        </div>
        <div class="brand-info">
          <h1 class="brand-title">
            <span class="brand-name">FinSense</span>
          </h1>
          <div class="brand-subtitle">智能金融助手</div>
        </div>
      </div>
      <!-- 切换按钮 -->
      <Button
        variant="ghost"
        size="sm"
        @click="$emit('toggle')"
        class="sidebar-toggle-btn"
      >
        <PanelLeftClose class="icon-sm" />
      </Button>
    </div>
    <div v-else class="sidebar-header-collapsed">
      <!-- Logo -->
      <div class="logo-icon-collapsed">
        <span class="logo-text">F</span>
      </div>
      <!-- 展开按钮 -->
      <Button
        variant="ghost"
        size="sm"
        @click="$emit('toggle')"
        class="sidebar-toggle-btn"
      >
        <PanelLeftOpen class="icon-sm" />
      </Button>
      <!-- 新对话按钮（收起状态） -->
      <Button
        @click="$emit('new-chat')"
        class="new-chat-btn-collapsed"
      >
        <Plus class="icon-xs" />
      </Button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { PanelLeftClose, PanelLeftOpen, Plus } from "lucide-vue-next";

interface Props {
  isExpanded: boolean;
}

defineProps<Props>();

defineEmits<{
  toggle: [];
  "new-chat": [];
}>();
</script>

<style scoped>
.sidebar-header {
  padding: 1rem;
}

.sidebar-header-expanded {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.sidebar-header-expanded:hover .logo-icon {
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.logo-section {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.logo-icon {
  width: 2.5rem;
  height: 2.5rem;
  background: linear-gradient(to bottom right, hsl(var(--primary)), hsl(var(--primary) / 0.8));
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  transition: all 0.2s;
}

.logo-text {
  color: hsl(var(--primary-foreground));
  font-weight: 700;
  font-size: 1.125rem;
}

.brand-info {
  display: flex;
  flex-direction: column;
}

.brand-title {
  font-size: 1.25rem;
  font-weight: 700;
  line-height: 1.2;
}

.brand-name {
  color: hsl(var(--foreground));
  font-weight: 800;
  letter-spacing: -0.025em;
}

.brand-subtitle {
  font-size: 0.75rem;
  color: hsl(var(--muted-foreground) / 0.7);
  font-weight: 500;
  letter-spacing: 0.05em;
}

.sidebar-toggle-btn {
  height: 2.5rem;
  width: 2.5rem;
  padding: 0;
  border-radius: 9999px;
  transition: all 0.2s;
}

.sidebar-toggle-btn:hover {
  background-color: hsl(var(--accent));
  transform: scale(1.1);
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  color: hsl(var(--primary));
}

.sidebar-toggle-btn:active {
  transform: scale(0.95);
}

.sidebar-header-collapsed {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
}

.logo-icon-collapsed {
  width: 2.5rem;
  height: 2.5rem;
  background: linear-gradient(to bottom right, hsl(var(--primary)), hsl(var(--primary) / 0.8));
  border-radius: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  transition: all 0.2s;
}

.logo-icon-collapsed:hover {
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  transform: scale(1.05);
}

.new-chat-btn-collapsed {
  height: 2.5rem;
  width: 2.5rem;
  padding: 0;
  border-radius: 9999px;
  background: linear-gradient(to right, hsl(var(--primary)), hsl(var(--primary) / 0.9));
  transition: all 0.2s;
}

.new-chat-btn-collapsed:hover {
  background: linear-gradient(to right, hsl(var(--primary) / 0.9), hsl(var(--primary) / 0.8));
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  transform: scale(1.1);
}

.new-chat-btn-collapsed:active {
  transform: scale(0.95);
}

/* 图标大小 */
.icon-xs {
  height: 1rem;
  width: 1rem;
}

.icon-sm {
  height: 1.25rem;
  width: 1.25rem;
  color: hsl(var(--primary-foreground));
}
</style>

