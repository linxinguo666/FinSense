<template>
  <div
    class="flex items-center bg-accent/30 rounded-full px-3 py-1 text-sm border border-border/50 hover:bg-accent/50 transition-colors duration-200"
    :title="fileTooltip"
  >
    <FileText class="h-4 w-4 mr-2 text-primary flex-shrink-0" />
    <span class="truncate max-w-24 text-foreground">{{ file.name }}</span>
    <Button
      v-if="removable"
      variant="ghost"
      size="sm"
      @click="handleRemove"
      class="ml-2 h-5 w-5 p-0 rounded-full hover:bg-destructive/20 hover:text-destructive flex-shrink-0"
      :title="'删除 ' + file.name"
    >
      <X class="h-3 w-3" />
    </Button>
  </div>
</template>

<script setup lang="ts">
import { Button } from "@/components/ui/button";
import type { UploadedFile } from "@/types/file-upload";
import { FileText, X } from "lucide-vue-next";
import { computed } from "vue";

interface Props {
  file: UploadedFile;
  removable?: boolean;
  showDetails?: boolean;
}

interface Emits {
  (e: "remove", fileId: string): void;
}

const props = withDefaults(defineProps<Props>(), {
  removable: true,
  showDetails: true,
});

const emit = defineEmits<Emits>();

const fileTooltip = computed(() => {
  if (!props.showDetails) return props.file.name;

  const sizeInKB = Math.round(props.file.size / 1024);
  const sizeText =
    sizeInKB > 1024
      ? `${Math.round((sizeInKB / 1024) * 10) / 10} MB`
      : `${sizeInKB} KB`;

  return `文件名: ${props.file.name}\n大小: ${sizeText}\n类型: ${props.file.type}\n上传时间: ${props.file.uploadedAt.toLocaleString()}`;
});

const handleRemove = () => {
  emit("remove", props.file.id);
};
</script>
