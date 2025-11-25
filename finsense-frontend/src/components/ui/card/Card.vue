<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const cardClasses = computed(() => {
  const classes = ['card']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <div
    data-slot="card"
    :class="cardClasses"
  >
    <slot />
  </div>
</template>

<style scoped>
.card {
  background-color: hsl(var(--card));
  color: hsl(var(--card-foreground));
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  border-radius: 0.75rem;
  border: 1px solid hsl(var(--border));
  padding: 1.5rem 0;
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
}
</style>
