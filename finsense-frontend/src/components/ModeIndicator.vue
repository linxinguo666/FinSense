<template>
  <div class="flex items-center space-x-2 px-2 py-1 rounded-full bg-muted/30">
    <div
      class="w-2 h-2 rounded-full transition-all duration-300"
      :class="indicatorClass"
    />
    <span class="text-xs text-muted-foreground font-medium">
      {{ modeText }}
    </span>
    <div
      v-if="loading"
      class="w-3 h-3 border border-primary border-t-transparent rounded-full animate-spin"
    />
  </div>
</template>

<script setup lang="ts">
import { ChatMode } from "@/types/file-upload";
import { computed } from "vue";

interface Props {
  mode: ChatMode;
  loading?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  loading: false,
});

const indicatorClass = computed(() => {
  if (props.mode === ChatMode.RAG) {
    return "bg-primary animate-pulse shadow-sm shadow-primary/50";
  }
  return "bg-muted-foreground";
});

const modeText = computed(() => {
  return props.mode === ChatMode.RAG ? "RAG 模式" : "常规模式";
});
</script>
