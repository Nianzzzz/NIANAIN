<template>
  <div class="flex items-center gap-1">
    <button
      @click="$emit('open-kb')"
      class="flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-lg transition-colors"
      :class="active === 'knowledge'
        ? 'bg-violet-600/20 text-violet-400'
        : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800'"
      title="知识库"
    >
      <BookOpen class="w-3.5 h-3.5" />
      <span>知识库</span>
    </button>
    <button
      @click="$emit('open-notes')"
      class="flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-lg transition-colors"
      :class="active === 'notes'
        ? 'bg-violet-600/20 text-violet-400'
        : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800'"
      title="笔记"
    >
      <StickyNote class="w-3.5 h-3.5" />
      <span>笔记</span>
    </button>
    <button
      @click="$emit('open-settings')"
      class="flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-lg transition-colors"
      :class="active === 'settings'
        ? 'bg-violet-600/20 text-violet-400'
        : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800'"
      title="设置"
    >
      <Settings class="w-3.5 h-3.5" />
      <span>设置</span>
    </button>
  </div>
</template>

<script setup>
import { BookOpen, StickyNote, Settings } from 'lucide-vue-next'

defineProps({
  active: {
    type: String,
    default: ''
  }
})

defineEmits(['open-kb', 'open-notes', 'open-settings'])
</script>