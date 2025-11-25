<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const titleClasses = computed(() => {
  const classes = ['card-title']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <h3
    data-slot="card-title"
    :class="titleClasses"
  >
    <slot />
  </h3>
</template>

<style scoped>
.card-title {
  line-height: 1;
  font-weight: 600;
}
</style>
