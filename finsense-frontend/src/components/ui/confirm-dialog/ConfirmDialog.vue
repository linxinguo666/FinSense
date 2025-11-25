<template>
  <div
    v-if="isVisible"
    class="confirm-dialog-overlay"
    @click="handleBackdropClick"
  >
    <div
      class="confirm-dialog-container"
      :class="{ 'dialog-animate-in': isVisible, 'dialog-animate-out': !isVisible }"
      @click.stop
    >
      <!-- 标题 -->
      <h3 class="confirm-dialog-title">
        {{ title }}
      </h3>

      <!-- 描述 -->
      <p class="confirm-dialog-description">
        {{ description }}
      </p>

      <!-- 按钮区域 -->
      <div class="confirm-dialog-actions">
        <Button
          @click="handleConfirm"
          class="confirm-btn"
        >
          {{ confirmText }}
        </Button>
        <Button
          variant="ghost"
          @click="handleCancel"
          class="cancel-btn"
        >
          {{ cancelText }}
        </Button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { ref, watch } from "vue";

interface Props {
  visible?: boolean;
  title?: string;
  description?: string;
  confirmText?: string;
  cancelText?: string;
}

interface Emits {
  (e: "update:visible", value: boolean): void;
  (e: "confirm"): void;
  (e: "cancel"): void;
}

const props = withDefaults(defineProps<Props>(), {
  visible: false,
  title: "确认操作",
  description: "您确定要执行此操作吗？",
  confirmText: "确认",
  cancelText: "取消",
});

const emit = defineEmits<Emits>();

const isVisible = ref(props.visible);

// 监听props变化
watch(
  () => props.visible,
  (newValue) => {
    isVisible.value = newValue;
  }
);

const handleConfirm = () => {
  emit("confirm");
  closeDialog();
};

const handleCancel = () => {
  emit("cancel");
  closeDialog();
};

const handleBackdropClick = () => {
  handleCancel();
};

const closeDialog = () => {
  isVisible.value = false;
  emit("update:visible", false);
};
</script>

<style scoped>
/* 对话框覆盖层 */
.confirm-dialog-overlay {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
}

/* 对话框容器 */
.confirm-dialog-container {
  background-color: white;
  border-radius: 1.5rem;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
  padding: 2.5rem;
  max-width: 24rem;
  width: 100%;
  margin: 0 1rem;
  transform: scale(1);
  transition: all 0.3s;
}

/* 标题 */
.confirm-dialog-title {
  font-size: 1.5rem;
  font-weight: 600;
  text-align: center;
  margin-bottom: 1.5rem;
  color: rgb(17, 24, 39);
  line-height: 1.2;
}

/* 描述 */
.confirm-dialog-description {
  color: rgb(107, 114, 128);
  text-align: center;
  margin-bottom: 2.5rem;
  line-height: 1.625;
  font-size: 1rem;
}

/* 按钮区域 */
.confirm-dialog-actions {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.confirm-btn {
  width: 100%;
  border-radius: 9999px;
  background-color: black !important;
  color: white !important;
  padding: 1.25rem 0;
  font-size: 1rem;
  font-weight: 500;
  transition: all 0.2s;
}

.confirm-btn:hover {
  background-color: rgb(31, 41, 55) !important;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.cancel-btn {
  width: 100%;
  border-radius: 9999px;
  color: rgb(55, 65, 81);
  padding: 1.25rem 0;
  font-size: 1rem;
  font-weight: 500;
  transition: all 0.2s;
  border: 1px solid rgb(209, 213, 219);
}

.cancel-btn:hover {
  background-color: rgb(243, 244, 246);
  border-color: rgb(156, 163, 175);
}

/* 动画 */
@keyframes animate-in {
  from {
    opacity: 0;
    transform: scale(0.95) translateY(-10px);
  }
  to {
    opacity: 1;
    transform: scale(1) translateY(0);
  }
}

@keyframes animate-out {
  from {
    opacity: 1;
    transform: scale(1) translateY(0);
  }
  to {
    opacity: 0;
    transform: scale(0.95) translateY(-10px);
  }
}

.dialog-animate-in {
  animation: animate-in 0.3s ease-out;
}

.dialog-animate-out {
  animation: animate-out 0.3s ease-in;
}
</style>
