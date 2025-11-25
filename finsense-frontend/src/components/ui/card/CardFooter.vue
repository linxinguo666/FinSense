<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const footerClasses = computed(() => {
  const classes = ['card-footer']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <div
    data-slot="card-footer"
    :class="footerClasses"
  >
    <slot />
  </div>
</template>

<style scoped>
.card-footer {
  display: flex;
  align-items: center;
  padding: 0 1.5rem;
}

/* 当有 border-t 类时 */
:global(.border-t) .card-footer {
  padding-top: 1.5rem;
}
</style>
