<template>
  <aside
    class="h-full bg-white dark:bg-zinc-950 border-r border-zinc-200 dark:border-zinc-800 flex flex-col transition-all duration-200 relative"
    :class="collapsed ? 'w-16' : 'w-64'"
  >
    <!-- Logo 区域 -->
    <div class="p-3 border-b border-zinc-200 dark:border-zinc-800 flex items-center gap-2.5" :class="collapsed ? 'justify-center' : ''">
      <div class="w-8 h-8 bg-gradient-to-br from-violet-600 to-purple-600 rounded-lg flex items-center justify-center flex-shrink-0">
        <Bot class="w-4 h-4 text-white" />
      </div>
      <div v-if="!collapsed" class="min-w-0 flex-1">
        <h1 class="text-sm font-semibold text-zinc-900 dark:text-zinc-100 truncate">NIANAIN</h1>
        <p class="text-xs text-zinc-500">RAG 知识库</p>
      </div>
    </div>

    <!-- 新建对话按钮 -->
    <div class="p-2">
      <button
        @click="$emit('new-chat')"
        class="w-full flex items-center justify-center gap-2 px-3 py-2 bg-violet-600 text-white rounded-lg hover:bg-violet-500 transition-all hover:scale-[1.02] active:scale-[0.98] text-sm font-medium"
        :title="collapsed ? '新建对话' : ''"
      >
        <Plus class="w-4 h-4 flex-shrink-0" />
        <span v-if="!collapsed">新建对话</span>
      </button>
    </div>

    <!-- 历史会话列表 -->
    <div class="flex-1 overflow-y-auto p-1.5">
      <div v-if="!collapsed" class="text-xs font-medium text-zinc-500 uppercase tracking-wider px-2 py-1.5">
        对话历史
      </div>
      <div v-if="sessions.length === 0 && !collapsed" class="text-sm text-zinc-400 dark:text-zinc-600 text-center py-8">
        暂无历史对话
      </div>
      <div v-else class="space-y-0.5">
        <div
          v-for="session in sessions"
          :key="session.id"
          class="group flex items-center"
        >
          <button
            @click="$emit('select-session', session.id)"
            class="flex-1 text-left px-2 py-1.5 rounded-lg text-sm text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200 hover:bg-zinc-200 dark:hover:bg-zinc-900 transition-all truncate flex items-center gap-2 min-w-0"
            :class="{ 'bg-zinc-200 dark:bg-zinc-900 text-zinc-800 dark:text-zinc-200': session.id === currentSessionId }"
            :title="collapsed ? session.title : ''"
          >
            <MessageSquare class="w-4 h-4 flex-shrink-0" />
            <span v-if="!collapsed" class="truncate">{{ session.title }}</span>
          </button>
          <!-- 删除按钮 -->
          <button
            v-if="!collapsed"
            @click.stop="$emit('delete-session', session.id)"
            class="p-1 text-zinc-400 dark:text-zinc-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all flex-shrink-0"
            title="删除对话"
          >
            <Trash2 class="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>

<!-- 底部：用户信息 -->
<div class="p-2 border-t border-zinc-200 dark:border-zinc-800">
  <UserMenu :user="user" @logout="$emit('logout')" />
</div>

    <!-- 收起/展开按钮 -->
    <button
      @click="$emit('toggle-collapse')"
      class="absolute -right-3 top-4 w-6 h-6 bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-full flex items-center justify-center shadow-sm hover:shadow-md hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-all z-10 group"
      :title="collapsed ? '展开侧边栏' : '收起侧边栏'"
    >
      <ChevronLeft v-if="!collapsed" class="w-3.5 h-3.5 text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300 transition-colors" />
      <ChevronRight v-else class="w-3.5 h-3.5 text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300 transition-colors" />
    </button>
  </aside>
</template>

<script setup>
import { Bot, Plus, MessageSquare, Trash2, ChevronLeft, ChevronRight } from 'lucide-vue-next'
import UserMenu from './UserMenu.vue'

defineProps({
  sessions: { type: Array, default: () => [] },
  currentSessionId: { type: [String, Number], default: null },
  collapsed: { type: Boolean, default: false },
  user: { type: Object, default: null }
})

defineEmits(['new-chat', 'select-session', 'toggle-collapse', 'delete-session', 'logout'])
</script>
