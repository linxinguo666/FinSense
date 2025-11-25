<script setup lang="ts">
import type { PrimitiveProps } from "reka-ui"
import type { HTMLAttributes } from "vue"
import { reactiveOmit } from "@vueuse/core"
import { Primitive } from "reka-ui"
import { computed } from "vue"

const props = withDefaults(defineProps<PrimitiveProps & {
  variant?: "default" | "secondary" | "destructive" | "outline"
  class?: HTMLAttributes["class"]
}>(), {
  variant: "default",
})

const delegatedProps = reactiveOmit(props, "class", "variant")

const badgeClasses = computed(() => {
  const classes = ['badge', `badge-${props.variant}`]
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <Primitive
    data-slot="badge"
    :class="badgeClasses"
    v-bind="delegatedProps"
  >
    <slot />
  </Primitive>
</template>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 0.375rem;
  border: 1px solid;
  padding: 0.125rem 0.5rem;
  font-size: 0.75rem;
  font-weight: 500;
  width: fit-content;
  white-space: nowrap;
  flex-shrink: 0;
  gap: 0.25rem;
  transition: color 0.2s, box-shadow 0.2s;
  overflow: hidden;
}

.badge :deep(svg) {
  width: 0.75rem;
  height: 0.75rem;
  pointer-events: none;
}

.badge:focus-visible {
  border-color: hsl(var(--ring));
  box-shadow: 0 0 0 3px hsl(var(--ring) / 0.5);
}

.badge[aria-invalid="true"] {
  border-color: hsl(var(--destructive));
  box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.2);
}

/* 变体样式 */
.badge-default {
  border-color: transparent;
  background-color: hsl(var(--primary));
  color: hsl(var(--primary-foreground));
}

a.badge-default:hover {
  background-color: hsl(var(--primary) / 0.9);
}

.badge-secondary {
  border-color: transparent;
  background-color: hsl(var(--secondary));
  color: hsl(var(--secondary-foreground));
}

a.badge-secondary:hover {
  background-color: hsl(var(--secondary) / 0.9);
}

.badge-destructive {
  border-color: transparent;
  background-color: hsl(var(--destructive));
  color: white;
}

.badge-destructive:focus-visible {
  box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.2);
}

a.badge-destructive:hover {
  background-color: hsl(var(--destructive) / 0.9);
}

.badge-outline {
  color: hsl(var(--foreground));
}

a.badge-outline:hover {
  background-color: hsl(var(--accent));
  color: hsl(var(--accent-foreground));
}

/* 暗色模式 */
@media (prefers-color-scheme: dark) {
  .badge-destructive {
    background-color: hsl(var(--destructive) / 0.6);
  }
  
  .badge-destructive:focus-visible {
    box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.4);
  }
  
  .badge[aria-invalid="true"] {
    box-shadow: 0 0 0 3px hsl(var(--destructive) / 0.4);
  }
}
</style>
