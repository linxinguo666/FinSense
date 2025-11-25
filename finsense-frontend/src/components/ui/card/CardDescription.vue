<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const descriptionClasses = computed(() => {
  const classes = ['card-description']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <p
    data-slot="card-description"
    :class="descriptionClasses"
  >
    <slot />
  </p>
</template>

<style scoped>
.card-description {
  color: hsl(var(--muted-foreground));
  font-size: 0.875rem;
}
</style>
