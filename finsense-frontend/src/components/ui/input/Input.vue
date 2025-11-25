<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { useVModel } from "@vueuse/core"
import { computed } from "vue"

const props = defineProps<{
  defaultValue?: string | number
  modelValue?: string | number
  class?: HTMLAttributes["class"]
}>()

const emits = defineEmits<{
  (e: "update:modelValue", payload: string | number): void
}>()

const modelValue = useVModel(props, "modelValue", emits, {
  passive: true,
  defaultValue: props.defaultValue,
})

const inputClasses = computed(() => {
  const classes = ['custom-input']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <input
    v-model="modelValue"
    data-slot="input"
    :class="inputClasses"
  >
</template>

<style scoped>
.custom-input {
  height: 2.25rem;
  width: 100%;
  min-width: 0;
  border-radius: 0.375rem;
  border: 1px solid hsl(var(--input));
  background-color: transparent;
  padding: 0.25rem 0.75rem;
  font-size: 1rem;
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
  transition: color 0.2s, box-shadow 0.2s;
  outline: none;
  user-select: text;
  -webkit-user-select: text;
}

@media (min-width: 768px) {
  .custom-input {
    font-size: 0.875rem;
  }
}

.custom-input::placeholder {
  color: hsl(var(--muted-foreground));
}

.custom-input:focus-visible {
  border-color: hsl(var(--ring));
  box-shadow: 0 0 0 3px hsl(var(--ring) / 0.5);
}

.custom-input[aria-invalid="true"] {
  border-color: hsl(var(--destructive));
  box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.2);
}

.custom-input:disabled {
  pointer-events: none;
  cursor: not-allowed;
  opacity: 0.5;
}

/* 文件上传输入框样式 */
.custom-input::file-selector-button,
.custom-input::-webkit-file-upload-button {
  display: inline-flex;
  height: 1.75rem;
  border: 0;
  background-color: transparent;
  font-size: 0.875rem;
  font-weight: 500;
  color: hsl(var(--foreground));
}

/* 暗色模式 */
@media (prefers-color-scheme: dark) {
  .custom-input {
    background-color: hsl(var(--input) / 0.3);
  }
  
  .custom-input[aria-invalid="true"] {
    box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.4);
  }
}
</style>
