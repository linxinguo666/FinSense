<template>
  <div
    v-if="isVisible"
    class="auth-dialog-overlay"
    @click.self="handleBackdropClick"
  >
    <div
      class="auth-dialog-container"
      :class="{ 'dialog-animate-in': isVisible, 'dialog-animate-out': !isVisible }"
      @click.stop
    >
      <!-- 标题区域 -->
      <div class="dialog-header">
        <Transition name="slide-fade" mode="out-in">
          <div :key="isLogin ? 'login' : 'register'">
            <h3 class="dialog-title">
              {{ isLogin ? "登录账户" : "创建账户" }}
            </h3>
            <p class="dialog-subtitle">
              {{
                isLogin ? "欢迎回来，请登录您的账户" : "创建您的 FinSense 账户"
              }}
            </p>
          </div>
        </Transition>
      </div>

      <!-- 表单区域 -->
      <form @submit.prevent="handleSubmit" class="dialog-form">
        <!-- 用户名输入框（仅注册显示） -->
        <Transition name="slide-down" mode="out-in">
          <div v-if="!isLogin" key="username-field" class="form-field">
            <label for="username" class="form-label"
              >用户名</label
            >
            <Input
              id="username"
              v-model="formData.username"
              type="text"
              placeholder="请输入用户名"
              class="auth-input"
              :class="{ 'input-error': errors.username }"
            />
            <p v-if="errors.username" class="error-text">
              {{ errors.username }}
            </p>
          </div>
        </Transition>

        <!-- 邮箱输入框 -->
        <div class="form-field">
          <label for="email" class="form-label"
            >邮箱</label
          >
          <Input
            id="email"
            v-model="formData.email"
            type="email"
            placeholder="请输入您的邮箱地址"
            class="auth-input"
            :class="{ 'input-error': errors.email }"
          />
          <p v-if="errors.email" class="error-text">
            {{ errors.email }}
          </p>
        </div>

        <!-- 密码输入框 -->
        <div class="form-field">
          <label for="password" class="form-label"
            >密码</label
          >
          <div class="password-input-wrapper">
            <Input
              id="password"
              v-model="formData.password"
              :type="showPassword ? 'text' : 'password'"
              placeholder="请输入您的密码"
              class="auth-input password-input"
              :class="{ 'input-error': errors.password }"
            />
            <button
              type="button"
              @click="showPassword = !showPassword"
              class="password-toggle-btn"
            >
              <Eye v-if="!showPassword" class="toggle-icon" />
              <EyeOff v-else class="toggle-icon" />
            </button>
          </div>
          <p v-if="errors.password" class="error-text">
            {{ errors.password }}
          </p>
        </div>

        <!-- 确认密码输入框（仅注册显示） -->
        <Transition name="slide-down" mode="out-in">
          <div v-if="!isLogin" key="confirm-password-field" class="form-field">
            <label
              for="confirmPassword"
              class="form-label"
              >确认密码</label
            >
            <div class="password-input-wrapper">
              <Input
                id="confirmPassword"
                v-model="formData.confirmPassword"
                :type="showConfirmPassword ? 'text' : 'password'"
                placeholder="请再次输入密码"
                class="auth-input password-input"
                :class="{ 'input-error': errors.confirmPassword }"
              />
              <button
                type="button"
                @click="showConfirmPassword = !showConfirmPassword"
                class="password-toggle-btn"
              >
                <Eye v-if="!showConfirmPassword" class="toggle-icon" />
                <EyeOff v-else class="toggle-icon" />
              </button>
            </div>
            <p v-if="errors.confirmPassword" class="error-text">
              {{ errors.confirmPassword }}
            </p>
          </div>
        </Transition>

        <!-- 提交按钮 -->
        <Button
          type="submit"
          :disabled="isLoading"
          class="submit-btn"
        >
          <Transition name="button-text" mode="out-in">
            <span v-if="!isLoading" :key="isLogin ? 'login' : 'register'">
              {{ isLogin ? "登录" : "注册" }}
            </span>
            <div
              v-else
              key="loading"
              class="loading-content"
            >
              <div class="loading-spinner"></div>
              <span>{{ isLogin ? "登录中..." : "注册中..." }}</span>
            </div>
          </Transition>
        </Button>
      </form>

      <!-- 取消按钮 -->
      <div class="cancel-section">
        <Button
          variant="ghost"
          @click="handleCancel"
          class="cancel-btn"
        >
          取消
        </Button>
      </div>

      <!-- 切换登录/注册 -->
      <div class="toggle-section">
        <Transition name="slide-fade" mode="out-in">
          <p
            :key="isLogin ? 'login' : 'register'"
            class="toggle-text"
          >
            {{ isLogin ? "还没有账户？" : "已有账户？" }}
            <button
              type="button"
              @click="toggleMode"
              class="toggle-link"
            >
              {{ isLogin ? "立即注册" : "立即登录" }}
            </button>
          </p>
        </Transition>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Eye, EyeOff } from "lucide-vue-next";
import { reactive, ref, watch } from "vue";

interface Props {
  visible?: boolean;
  initialMode?: "login" | "register";
}

interface Emits {
  (e: "update:visible", value: boolean): void;
  (e: "login", data: LoginData): void;
  (e: "register", data: RegisterData): void;
  (e: "cancel"): void;
}

interface LoginData {
  email: string;
  password: string;
}

interface RegisterData {
  username: string;
  email: string;
  password: string;
  confirmPassword: string;
}

const props = withDefaults(defineProps<Props>(), {
  visible: false,
  initialMode: "login",
});

const emit = defineEmits<Emits>();

const isVisible = ref(props.visible);
const isLogin = ref(props.initialMode === "login");
const isLoading = ref(false);

// 密码显示状态
const showPassword = ref(false);
const showConfirmPassword = ref(false);

// 表单数据
const formData = reactive({
  username: "",
  email: "",
  password: "",
  confirmPassword: "",
});

// 错误信息
const errors = reactive({
  username: "",
  email: "",
  password: "",
  confirmPassword: "",
});

// 监听props变化
watch(
  () => props.visible,
  (newValue) => {
    isVisible.value = newValue;
    if (newValue) {
      // 重置表单和错误信息
      resetForm();
    }
  }
);

watch(
  () => props.initialMode,
  (newValue) => {
    isLogin.value = newValue === "login";
  }
);

const resetForm = () => {
  formData.username = "";
  formData.email = "";
  formData.password = "";
  formData.confirmPassword = "";
  showPassword.value = false;
  showConfirmPassword.value = false;
  clearErrors();
};

const clearErrors = () => {
  errors.username = "";
  errors.email = "";
  errors.password = "";
  errors.confirmPassword = "";
};

const validateForm = (): boolean => {
  clearErrors();
  let isValid = true;

  // 验证邮箱
  if (!formData.email) {
    errors.email = "请输入邮箱地址";
    isValid = false;
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
    errors.email = "请输入有效的邮箱地址";
    isValid = false;
  }

  // 验证密码
  if (!formData.password) {
    errors.password = "请输入密码";
    isValid = false;
  } else if (formData.password.length < 6) {
    errors.password = "密码长度至少6位";
    isValid = false;
  }

  // 注册模式的额外验证
  if (!isLogin.value) {
    // 验证用户名
    if (!formData.username) {
      errors.username = "请输入用户名";
      isValid = false;
    } else if (formData.username.length < 2) {
      errors.username = "用户名长度至少2位";
      isValid = false;
    }

    // 验证确认密码
    if (!formData.confirmPassword) {
      errors.confirmPassword = "请确认密码";
      isValid = false;
    } else if (formData.password !== formData.confirmPassword) {
      errors.confirmPassword = "两次输入的密码不一致";
      isValid = false;
    }
  }

  return isValid;
};

const handleSubmit = async () => {
  if (!validateForm()) {
    return;
  }

  isLoading.value = true;

  try {
    // 模拟API调用延迟
    await new Promise((resolve) => setTimeout(resolve, 1000));

    if (isLogin.value) {
      emit("login", {
        email: formData.email,
        password: formData.password,
      });
    } else {
      emit("register", {
        username: formData.username,
        email: formData.email,
        password: formData.password,
        confirmPassword: formData.confirmPassword,
      });
    }

    closeDialog();
  } catch (error) {
    console.error("操作失败:", error);
  } finally {
    isLoading.value = false;
  }
};

const toggleMode = () => {
  isLogin.value = !isLogin.value;
  resetForm();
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
  resetForm();
};
</script>

<style scoped>
/* 对话框覆盖层 */
.auth-dialog-overlay {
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
.auth-dialog-container {
  background-color: white;
  border-radius: 1.5rem;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
  padding: 2.5rem;
  max-width: 28rem;
  width: 100%;
  margin: 0 1rem;
  transition: all 0.3s;
  user-select: text;
  -webkit-user-select: text;
}

/* 对话框头部 */
.dialog-header {
  text-align: center;
  margin-bottom: 2rem;
}

.dialog-title {
  font-size: 1.5rem;
  font-weight: 600;
  color: rgb(17, 24, 39);
  line-height: 1.2;
  margin-bottom: 0.5rem;
}

.dialog-subtitle {
  color: rgb(107, 114, 128);
  font-size: 1rem;
}

/* 表单 */
.dialog-form {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  user-select: text;
  -webkit-user-select: text;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  user-select: text;
  -webkit-user-select: text;
}

.form-label {
  font-size: 0.875rem;
  font-weight: 500;
  color: rgb(55, 65, 81);
}

/* 输入框样式 */
.auth-input {
  width: 100%;
  height: 3rem;
  border-radius: 1rem;
  border: 1px solid rgb(209, 213, 219);
  padding: 0 1rem;
  user-select: text;
  -webkit-user-select: text;
}

.auth-input:focus,
.auth-input:focus-visible {
  border-color: rgb(209, 213, 219);
  box-shadow: none;
  outline: none;
}

.input-error {
  border-color: rgb(239, 68, 68);
}

.input-error:focus,
.input-error:focus-visible {
  border-color: rgb(239, 68, 68);
}

.error-text {
  color: rgb(239, 68, 68);
  font-size: 0.75rem;
}

/* 密码输入框 */
.password-input-wrapper {
  position: relative;
  user-select: text;
  -webkit-user-select: text;
}

.password-input {
  padding-right: 3rem;
}

.password-toggle-btn {
  position: absolute;
  right: 0.75rem;
  top: 50%;
  transform: translateY(-50%);
  background: none;
  border: none;
  cursor: pointer;
  color: rgb(156, 163, 175);
  transition: color 0.2s;
  user-select: none;
  -webkit-user-select: none;
  pointer-events: auto;
}

.password-toggle-btn:hover {
  color: rgb(75, 85, 99);
}

.toggle-icon {
  height: 1.25rem;
  width: 1.25rem;
}

/* 提交按钮 */
.submit-btn {
  width: 100%;
  border-radius: 9999px;
  background-color: black !important;
  color: white !important;
  padding: 1.25rem 0;
  font-size: 1rem;
  font-weight: 500;
  transition: all 0.2s;
}

.submit-btn:hover {
  background-color: rgb(31, 41, 55) !important;
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.submit-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.loading-content {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
}

.loading-spinner {
  width: 1rem;
  height: 1rem;
  border: 2px solid white;
  border-top-color: transparent;
  border-radius: 9999px;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* 取消按钮 */
.cancel-section {
  margin-top: 1.5rem;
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

/* 切换区域 */
.toggle-section {
  margin-top: 1.5rem;
  text-align: center;
}

.toggle-text {
  color: rgb(107, 114, 128);
  font-size: 0.875rem;
}

.toggle-link {
  color: hsl(var(--primary));
  font-weight: 500;
  margin-left: 0.25rem;
  background: none;
  border: none;
  cursor: pointer;
  transition: color 0.2s;
  position: relative;
  display: inline-block;
}

.toggle-link:hover {
  color: hsl(var(--primary) / 0.8);
}

.toggle-link::after {
  content: "";
  position: absolute;
  left: 0;
  bottom: -2px;
  width: 0;
  height: 1.5px;
  background: currentColor;
  transition: width 0.3s ease-in-out;
}

.toggle-link:hover::after {
  width: 100%;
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

/* 滑动淡入淡出动画 */
.slide-fade-enter-active,
.slide-fade-leave-active {
  transition: all 0.3s ease;
}

.slide-fade-enter-from {
  opacity: 0;
  transform: translateX(10px);
}

.slide-fade-leave-to {
  opacity: 0;
  transform: translateX(-10px);
}

/* 向下滑入动画（用于表单字段） */
.slide-down-enter-active {
  transition: all 0.3s ease;
}

.slide-down-leave-active {
  transition: all 0.2s ease;
}

.slide-down-enter-from {
  opacity: 0;
  transform: translateY(-20px);
  max-height: 0;
}

.slide-down-leave-to {
  opacity: 0;
  transform: translateY(-10px);
  max-height: 0;
}

.slide-down-enter-to,
.slide-down-leave-from {
  opacity: 1;
  transform: translateY(0);
  max-height: 200px;
}

/* 按钮文字切换动画 */
.button-text-enter-active,
.button-text-leave-active {
  transition: all 0.25s ease;
}

.button-text-enter-from {
  opacity: 0;
  transform: scale(0.9);
}

.button-text-leave-to {
  opacity: 0;
  transform: scale(0.9);
}
</style>
