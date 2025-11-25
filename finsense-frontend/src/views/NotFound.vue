<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AlertTriangle, Home } from "lucide-vue-next";
import { useRouter } from "vue-router";

const router = useRouter();

const goHome = () => {
  router.push("/homepage");
};
</script>

<template>
  <div
    class="min-h-screen bg-gradient-to-br from-background to-muted/20 flex items-center justify-center p-4"
  >
    <div class="max-w-md w-full text-center space-y-8 p-6 rounded-3xl">
      <!-- 404 图标和数字 -->
      <div class="flex items-center justify-center space-x-6">
        <div
          class="w-20 h-20 rounded-full bg-muted/40 flex items-center justify-center"
        >
          <AlertTriangle class="w-10 h-10 text-muted-foreground" />
        </div>
        <h1 class="text-6xl font-bold text-foreground/90 tracking-tight">
          404
        </h1>
      </div>

      <!-- 主要内容卡片 -->
      <Card class="border-0 shadow-lg bg-card/80 backdrop-blur-sm rounded-2xl">
        <CardContent class="pt-8 pb-8 px-8">
          <div class="space-y-6">
            <div class="space-y-3">
              <h2 class="text-2xl font-semibold text-foreground">页面未找到</h2>
              <p class="text-muted-foreground text-base leading-relaxed">
                抱歉，您访问的页面似乎不存在。可能是页面已被移动、删除，或者您输入的网址有误。
              </p>
            </div>

            <div class="space-y-2.5">
              <p class="text-base text-muted-foreground font-medium">
                您可以尝试以下操作：
              </p>
              <div class="space-y-0">
                <div
                  class="flex items-center space-x-2.5 p-2 rounded-md bg-muted/20 hover:bg-muted/30 transition-colors"
                >
                  <div
                    class="w-5 h-5 bg-primary/10 rounded-full flex items-center justify-center flex-shrink-0"
                  >
                    <span class="text-xs font-semibold text-primary">1</span>
                  </div>
                  <span class="text-sm text-muted-foreground"
                    >检查网址拼写是否正确</span
                  >
                </div>
                <div
                  class="flex items-center space-x-2.5 p-2 rounded-md bg-muted/20 hover:bg-muted/30 transition-colors"
                >
                  <div
                    class="w-5 h-5 bg-primary/10 rounded-full flex items-center justify-center flex-shrink-0"
                  >
                    <span class="text-xs font-semibold text-primary">2</span>
                  </div>
                  <span class="text-sm text-muted-foreground"
                    >返回首页重新开始</span
                  >
                </div>
                <div
                  class="flex items-center space-x-2.5 p-2 rounded-md bg-muted/20 hover:bg-muted/30 transition-colors"
                >
                  <div
                    class="w-5 h-5 bg-primary/10 rounded-full flex items-center justify-center flex-shrink-0"
                  >
                    <span class="text-xs font-semibold text-primary">3</span>
                  </div>
                  <span class="text-sm text-muted-foreground"
                    >使用浏览器的后退按钮</span
                  >
                </div>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="pt-4">
              <Button
                @click="goHome"
                class="w-full sm:w-auto px-10 py-3.5 text-base font-semibold bg-primary hover:bg-primary/90 text-primary-foreground rounded-2xl transition-all duration-200 ease-in-out transform hover:scale-[1.02] active:scale-[0.98] shadow-lg hover:shadow-xl"
              >
                <Home class="w-5 h-5 mr-2.5" />
                返回首页
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <!-- 底部信息 -->
      <p class="text-xs text-muted-foreground">
        如果问题持续存在，请联系技术支持
      </p>
    </div>
  </div>
</template>

<style scoped>
/* 添加一些自定义动画 */
.min-h-screen {
  animation: fadeIn 0.6s ease-out;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 按钮悬浮效果增强 */
button:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

/* 卡片悬浮效果 */
.bg-card\/80 {
  transition: transform 0.2s ease-in-out;
}

.bg-card\/80:hover {
  transform: translateY(-2px);
}
</style>
