<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const headerClasses = computed(() => {
  const classes = ['card-header']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <div
    data-slot="card-header"
    :class="headerClasses"
  >
    <slot />
  </div>
</template>

<style scoped>
.card-header {
  container-type: inline-size;
  container-name: card-header;
  display: grid;
  grid-auto-rows: min-content;
  grid-template-rows: auto auto;
  align-items: start;
  gap: 0.375rem;
  padding: 0 1.5rem;
}

.card-header:has([data-slot="card-action"]) {
  grid-template-columns: 1fr auto;
}

/* 当有 border-b 类时 */
:global(.border-b) .card-header {
  padding-bottom: 1.5rem;
}
</style>
