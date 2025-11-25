<script setup lang="ts">
import { useVModel } from "@vueuse/core";
import type { HTMLAttributes } from "vue";
import { computed } from "vue";
defineOptions({ inheritAttrs: false });

const props = defineProps<{
  class?: HTMLAttributes["class"];
  defaultValue?: string | number;
  modelValue?: string | number;
}>();

const emits = defineEmits<{
  (e: "update:modelValue", payload: string | number): void;
}>();

const modelValue = useVModel(props, "modelValue", emits, {
  passive: true,
  defaultValue: props.defaultValue,
});

const textareaClasses = computed(() => {
  const classes = ['custom-textarea']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <textarea
    v-model="modelValue"
    data-slot="textarea"
    :class="textareaClasses"
    v-bind="$attrs"
  />
</template>

<style scoped>
.custom-textarea {
  display: flex;
  field-sizing: content;
  min-height: 4rem;
  width: 100%;
  border-radius: 0.375rem;
  border: 1px solid rgb(226, 226, 226);
  background-color: transparent;
  padding: 0.5rem 0.75rem;
  font-size: 1rem;
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
  transition: color 0.2s, box-shadow 0.2s;
  outline: none;
}

@media (min-width: 768px) {
  .custom-textarea {
    font-size: 1rem;
  }
}

.custom-textarea::placeholder {
  color: hsl(var(--muted-foreground));
}

.custom-textarea:focus-visible {
  border-color: rgb(180, 180, 180);
  box-shadow: 0 0 0 3px rgba(226, 226, 226, 0.2);
}

.custom-textarea[aria-invalid="true"] {
  border-color: hsl(var(--destructive));
  box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.2);
}

.custom-textarea:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

/* 暗色模式 */
@media (prefers-color-scheme: dark) {
  .custom-textarea {
    background-color: hsl(var(--input) / 0.3);
  }
  
  .custom-textarea[aria-invalid="true"] {
    box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.4);
  }
}
</style>
