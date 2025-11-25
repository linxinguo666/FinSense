<script setup lang="ts">
import type { AvatarFallbackProps } from "reka-ui"
import type { HTMLAttributes } from "vue"
import { reactiveOmit } from "@vueuse/core"
import { AvatarFallback } from "reka-ui"
import { computed } from "vue"

const props = defineProps<AvatarFallbackProps & { class?: HTMLAttributes["class"] }>()

const delegatedProps = reactiveOmit(props, "class")

const fallbackClasses = computed(() => {
  const classes = ['avatar-fallback']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <AvatarFallback
    data-slot="avatar-fallback"
    v-bind="delegatedProps"
    :class="fallbackClasses"
  >
    <slot />
  </AvatarFallback>
</template>

<style scoped>
.avatar-fallback {
  background-color: hsl(var(--muted));
  display: flex;
  width: 100%;
  height: 100%;
  align-items: center;
  justify-content: center;
  border-radius: 9999px;
}
</style>
