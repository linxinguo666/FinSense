<template>
  <div class="user-section">
    <div v-if="isLoggedIn">
      <div
        v-if="isExpanded"
        class="user-info-expanded"
      >
        <Avatar class="user-avatar">
          <AvatarFallback
            :class="getUserAvatarColor(user.name) + ' user-avatar-fallback'"
          >
            {{ getUserInitials(user.name) }}
          </AvatarFallback>
        </Avatar>
        <div class="user-details">
          <p class="user-name">{{ user.name }}</p>
          <p class="user-email">{{ user.email }}</p>
        </div>
        <Button
          variant="ghost"
          size="sm"
          @click="$emit('logout')"
          class="logout-btn"
        >
          <LogOut class="logout-icon" />
        </Button>
      </div>
      <div v-else class="user-avatar-collapsed">
        <Avatar class="user-avatar-small">
          <AvatarFallback
            :class="getUserAvatarColor(user.name) + ' user-avatar-fallback'"
          >
            {{ getUserInitials(user.name) }}
          </AvatarFallback>
        </Avatar>
      </div>
    </div>
    <div v-else>
      <div v-if="isExpanded" class="auth-buttons-expanded">
        <Button
          variant="default"
          size="sm"
          @click="$emit('show-login')"
          class="auth-btn-login"
        >
          登录
        </Button>
        <Button
          variant="outline"
          size="sm"
          @click="$emit('show-register')"
          class="auth-btn-register"
        >
          注册
        </Button>
      </div>
      <div v-else class="auth-buttons-collapsed">
        <Button
          variant="ghost"
          size="sm"
          @click="$emit('show-login')"
          class="auth-btn-icon"
        >
          <User class="icon-xs" />
        </Button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { LogOut, User } from "lucide-vue-next";

interface User {
  name: string;
  email: string;
}

interface Props {
  isExpanded: boolean;
  isLoggedIn: boolean;
  user: User;
}

defineProps<Props>();

defineEmits<{
  logout: [];
  "show-login": [];
  "show-register": [];
}>();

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
</script>

<style scoped>
.user-section {
  padding: 1rem;
  margin-top: auto;
}

.user-info-expanded {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem;
  border-radius: 1rem;
  background-color: hsl(var(--accent) / 0.3);
  transition: all 0.2s;
}

.user-info-expanded:hover {
  background-color: hsl(var(--accent) / 0.5);
}

.user-avatar {
  width: 2.5rem;
  height: 2.5rem;
  box-shadow: 0 0 0 2px hsl(var(--primary) / 0.2);
}

.user-avatar-fallback {
  color: white;
  font-weight: 700;
}

.user-details {
  flex: 1;
  min-width: 0;
}

.user-name {
  font-size: 0.875rem;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-email {
  font-size: 0.75rem;
  color: hsl(var(--muted-foreground));
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.logout-btn {
  border-radius: 9999px;
  transition: all 0.3s;
}

.logout-btn:hover {
  background-color: hsl(var(--destructive) / 0.2);
  color: hsl(var(--destructive));
  box-shadow: 0 20px 25px -5px hsl(var(--destructive) / 0.3);
  transform: scale(1.1);
}

.logout-btn:active {
  transform: scale(0.95);
}

.logout-icon {
  height: 1rem;
  width: 1rem;
  transition: transform 0.3s;
}

.logout-btn:hover .logout-icon {
  transform: rotate(12deg) scale(1.1);
}

.user-avatar-collapsed {
  display: flex;
  justify-content: center;
}

.user-avatar-small {
  width: 2.5rem;
  height: 2.5rem;
  box-shadow: 0 0 0 2px hsl(var(--primary) / 0.2);
  cursor: pointer;
  transition: all 0.2s;
}

.user-avatar-small:hover {
  box-shadow: 0 0 0 2px hsl(var(--primary) / 0.4);
  transform: scale(1.05);
}

/* 认证按钮 */
.auth-buttons-expanded {
  display: flex;
  gap: 0.5rem;
}

.auth-btn-login {
  flex: 1;
  border-radius: 9999px;
  background-color: black !important;
  color: white !important;
  font-weight: 500;
  transition: all 0.3s;
}

.auth-btn-login:hover {
  background-color: rgb(55, 65, 81) !important;
  box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.3);
  transform: scale(1.05) translateY(-2px);
}

.auth-btn-login:active {
  transform: scale(0.98);
}

.auth-btn-register {
  flex: 1;
  border-radius: 9999px;
  border: 1px solid rgb(209, 213, 219);
  color: rgb(55, 65, 81);
  font-weight: 500;
  transition: all 0.3s;
}

.auth-btn-register:hover {
  background-color: rgb(243, 244, 246);
  border-color: rgb(107, 114, 128);
  color: rgb(17, 24, 39);
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  transform: scale(1.05) translateY(-2px);
}

.auth-btn-register:active {
  transform: scale(0.98);
}

.auth-buttons-collapsed {
  display: flex;
  justify-content: center;
}

.auth-btn-icon {
  border-radius: 9999px;
  transition: all 0.3s ease-out;
}

.auth-btn-icon:hover {
  background-color: hsl(var(--accent));
  box-shadow: 0 10px 15px -3px hsl(var(--accent) / 0.3);
  transform: scale(1.15) translateY(-4px) rotate(3deg);
}

.icon-xs {
  height: 1rem;
  width: 1rem;
}
</style>

