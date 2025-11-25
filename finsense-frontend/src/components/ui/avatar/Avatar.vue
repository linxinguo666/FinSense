<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { AvatarRoot } from "reka-ui"
import { computed } from "vue"

const props = defineProps<{
  class?: HTMLAttributes["class"]
}>()

const avatarClasses = computed(() => {
  const classes = ['avatar-root']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <AvatarRoot
    data-slot="avatar"
    :class="avatarClasses"
  >
    <slot />
  </AvatarRoot>
</template>

<style scoped>
.avatar-root {
  position: relative;
  display: flex;
  width: 2rem;
  height: 2rem;
  flex-shrink: 0;
  overflow: hidden;
  border-radius: 9999px;
}
</style>
