<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const contentClasses = computed(() => {
  const classes = ['card-content']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <div
    data-slot="card-content"
    :class="contentClasses"
  >
    <slot />
  </div>
</template>

<style scoped>
.card-content {
  padding: 0 1.5rem;
}
</style>
