<script setup lang="ts">
import type { SeparatorProps } from "reka-ui"
import type { HTMLAttributes } from "vue"
import { reactiveOmit } from "@vueuse/core"
import { Separator } from "reka-ui"
import { computed } from "vue"

const props = withDefaults(defineProps<
  SeparatorProps & { class?: HTMLAttributes["class"] }
>(), {
  orientation: "horizontal",
  decorative: true,
})

const delegatedProps = reactiveOmit(props, "class")

const separatorClasses = computed(() => {
  const classes = ['separator-root']
  if (props.class) {
    classes.push(props.class as string)
  }
  return classes.join(' ')
})
</script>

<template>
  <Separator
    data-slot="separator-root"
    v-bind="delegatedProps"
    :class="separatorClasses"
  />
</template>

<style scoped>
.separator-root {
  background-color: hsl(var(--border));
  flex-shrink: 0;
}

.separator-root[data-orientation="horizontal"] {
  height: 1px;
  width: 100%;
}

.separator-root[data-orientation="vertical"] {
  height: 100%;
  width: 1px;
}
</style>
