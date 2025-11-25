<template>
  <div
    @click="$emit('click')"
    class="history-item"
    :class="{
      'history-item-active': isActive,
      'new-chat-animation': isNewlyCreated,
      'title-update-animation': isTitleUpdated
    }"
    :style="
      isNewlyCreated
        ? 'animation-duration: 0.5s; animation-fill-mode: both;'
        : ''
    "
  >
    <div class="history-item-content">
      <span class="history-item-title">{{ title || "新对话" }}</span>
      <Button
        variant="ghost"
        size="sm"
        @click.stop="$emit('delete')"
        class="history-item-delete"
      >
        <Trash2 class="icon-xs-delete" />
      </Button>
    </div>
    <p class="history-item-date">{{ formattedDate }}</p>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { Button } from "@/components/ui/button";
import { Trash2 } from "lucide-vue-next";

interface Props {
  title: string;
  updatedAt: string;
  isActive: boolean;
  isNewlyCreated: boolean;
  isTitleUpdated: boolean;
}

const props = defineProps<Props>();

defineEmits<{
  click: [];
  delete: [];
}>();

// 格式化日期显示
const formattedDate = computed(() => {
  try {
    const date = new Date(props.updatedAt);
    // 检查日期是否有效
    if (isNaN(date.getTime())) {
      return "无效日期";
    }

    // 格式化为 YYYY-MM-DD
    return date.toLocaleDateString("zh-CN", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    });
  } catch (error) {
    console.error("日期格式化失败:", error);
    return "日期错误";
  }
});
</script>

<style scoped>
.history-item {
  padding: 0.75rem;
  border-radius: 1rem;
  cursor: pointer;
  transition: all 0.3s;
}

.history-item:hover {
  background-color: hsl(var(--accent) / 0.5);
  transform: scale(1.02);
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
}

.history-item-active {
  background-color: hsl(var(--accent));
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
}

.history-item-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.history-item-title {
  font-size: 0.875rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.history-item-delete {
  opacity: 0;
  height: 1.5rem;
  width: 1.5rem;
  padding: 0;
  border-radius: 9999px;
  transition: all 0.3s;
}

.history-item:hover .history-item-delete {
  opacity: 1;
}

.history-item-delete:hover {
  background-color: hsl(var(--destructive) / 0.1);
  color: hsl(var(--destructive));
  transform: scale(1.1) rotate(12deg);
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.history-item-date {
  font-size: 0.75rem;
  color: hsl(var(--muted-foreground));
  margin-top: 0.25rem;
}

.icon-xs-delete {
  height: 0.75rem;
  width: 0.75rem;
  transition: transform 0.3s;
}

.history-item-delete:hover .icon-xs-delete {
  transform: scale(1.1);
}

/* 动画 */
@keyframes slide-in-top {
  0% {
    transform: translateY(-20px);
    opacity: 0;
  }
  100% {
    transform: translateY(0);
    opacity: 1;
  }
}

@keyframes glow-pulse {
  0%,
  100% {
    box-shadow:
      0 10px 25px -5px rgba(var(--primary), 0.4),
      0 0 0 0 rgba(var(--primary), 0.3);
  }
  50% {
    box-shadow:
      0 20px 40px -10px rgba(var(--primary), 0.6),
      0 0 0 8px rgba(var(--primary), 0.15);
  }
}

.new-chat-animation {
  animation:
    slide-in-top 0.5s cubic-bezier(0.16, 1, 0.3, 1),
    glow-pulse 2.5s ease-in-out infinite;
  animation-delay: 0s, 0.5s;
  background: linear-gradient(to right, hsl(var(--primary) / 0.3), hsl(var(--primary) / 0.15), hsl(var(--primary) / 0.05));
  box-shadow: 0 25px 50px -12px hsl(var(--primary) / 0.3);
  transform: translateY(0);
}

.new-chat-animation:hover {
  animation-play-state: running, paused;
  transform: scale(1.02);
  transition: transform 0.2s ease-out;
}

/* 标题更新动画 */
@keyframes title-update-flash {
  0% {
    background-color: hsl(var(--accent) / 0.3);
    box-shadow: 0 0 0 0 hsl(var(--primary) / 0.4);
  }
  50% {
    background-color: hsl(var(--primary) / 0.2);
    box-shadow: 0 0 0 8px hsl(var(--primary) / 0);
  }
  100% {
    background-color: hsl(var(--accent) / 0.3);
    box-shadow: 0 0 0 0 hsl(var(--primary) / 0);
  }
}

@keyframes title-text-highlight {
  0%, 100% {
    color: inherit;
  }
  50% {
    color: hsl(var(--primary));
    font-weight: 600;
  }
}

.title-update-animation {
  animation: title-update-flash 2s ease-in-out;
}

.title-update-animation .history-item-title {
  animation: title-text-highlight 2s ease-in-out;
}

.title-update-animation:hover {
  transform: scale(1.02);
  transition: transform 0.2s ease-out;
}
</style>

