<template>
  <div class="flex-1 flex flex-col h-full bg-white dark:bg-zinc-900">
    <!-- 顶部栏 -->
    <header class="h-14 px-4 flex items-center justify-between border-b border-zinc-200 dark:border-zinc-800 bg-white/80 dark:bg-zinc-900/80 backdrop-blur-sm flex-shrink-0 relative z-10">
      <div class="flex items-center gap-2 min-w-0">
        <!-- 模型选择器 -->
        <ModelSelector v-model="selectedModel" compact />
        <span class="w-px h-5 bg-zinc-300 dark:bg-zinc-700 hidden sm:block"></span>
        <!-- 标题 -->
        <h2 class="text-sm font-medium text-zinc-700 dark:text-zinc-200 truncate max-w-[200px] sm:max-w-[300px] hidden sm:block">
          {{ title }}
        </h2>
        <span
          v-if="isLoading"
          class="px-1.5 py-0.5 text-xs bg-violet-600/20 text-violet-400 rounded-full flex-shrink-0"
        >
          生成中
        </span>
      </div>

      <!-- 右侧：知识库切换 + 用户菜单 -->
      <div class="flex items-center gap-2 flex-shrink-0">
        <button
          @click="$emit('toggle-right-panel')"
          class="p-1.5 text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-800 rounded-lg transition-colors flex-shrink-0"
          title="知识库 / 设置"
        >
          <PanelRight class="w-4 h-4" />
        </button>
        <UserMenu :user="user" @logout="$emit('logout')" />
      </div>
    </header>

    <!-- 消息列表 -->
    <div ref="messagesContainer" class="flex-1 overflow-y-auto relative" @scroll="onScroll">
      <!-- 欢迎语（空状态） -->
      <div v-if="messages.length === 0" class="h-full flex flex-col items-center justify-center text-center px-8">
        <div class="w-20 h-20 mb-6 bg-gradient-to-br from-violet-600 to-purple-600 rounded-2xl flex items-center justify-center shadow-2xl shadow-violet-600/20">
          <Sparkles class="w-10 h-10 text-white" />
        </div>
        <h3 class="text-2xl font-semibold text-zinc-800 dark:text-zinc-100 mb-2">欢迎使用 NIANAIN</h3>
        <p class="text-zinc-500 max-w-md mb-6">
          专注于 AI 大模型技术学习与面试准备的 RAG 知识库系统
        </p>
        <div class="flex flex-wrap justify-center gap-2 max-w-lg">
          <button
            v-for="suggestion in suggestions"
            :key="suggestion"
            @click="handleSend(suggestion)"
            class="px-3 py-1.5 bg-zinc-200 dark:bg-zinc-800 hover:bg-zinc-300 dark:hover:bg-zinc-700 text-zinc-600 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200 text-sm rounded-lg transition-all"
          >
            {{ suggestion }}
          </button>
        </div>
      </div>

      <!-- 消息气泡 -->
      <div v-else class="py-8 max-w-4xl mx-auto w-full px-4">
        <div class="space-y-8">
          <MessageBubble
            v-for="(msg, idx) in messages"
            :key="idx"
            :message="msg"
            :is-loading="idx === messages.length - 1 && msg.role === 'assistant' && isLoading"
          />
        </div>
      </div>

      <!-- 滚动到底部按钮 -->
      <div
        v-if="showScrollBtn"
        class="sticky bottom-4 flex justify-center"
      >
        <button
          @click="scrollToBottom"
          class="p-2 bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-full shadow-lg hover:shadow-xl hover:scale-110 transition-all animate-bounce"
        >
          <ArrowDown class="w-4 h-4 text-zinc-600 dark:text-zinc-400" />
        </button>
      </div>
    </div>

    <!-- 输入框 -->
    <MessageInput
      v-model="inputText"
      :disabled="isLoading"
      :placeholder="inputPlaceholder"
      @send="handleSend"
      @upload="(file) => $emit('upload', file)"
    />
  </div>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import { Sparkles, PanelRight, ArrowDown } from 'lucide-vue-next'
import MessageBubble from './MessageBubble.vue'
import MessageInput from './MessageInput.vue'
import ModelSelector from './ModelSelector.vue'
import UserMenu from './UserMenu.vue'

const props = defineProps({
  title: { type: String, default: '新对话' },
  messages: { type: Array, default: () => [] },
  isLoading: { type: Boolean, default: false },
  lastResponseTime: { type: Number, default: null },
  inputPlaceholder: { type: String, default: '输入您的问题，Enter 发送...' },
  user: { type: Object, default: null }
})

const emit = defineEmits(['send', 'toggle-right-panel', 'logout', 'upload'])

const inputText = ref('')
const messagesContainer = ref(null)
const selectedModel = ref(
  localStorage.getItem('nianain_default_model') || 'qwen-max'
)

const suggestions = [
  '什么是 RAG？',
  '解释一下 Transformer 架构',
  '如何优化 Prompt？',
  'LLM 微调有哪些方法？'
]

// 自动滚动到底部（仅在用户未手动上滚时）
const showScrollBtn = ref(false)
const userScrolledUp = ref(false)

function onScroll() {
  if (!messagesContainer.value) return
  const el = messagesContainer.value
  const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  userScrolledUp.value = distFromBottom > 80
  showScrollBtn.value = userScrolledUp.value && props.messages.length > 0
}

function scrollToBottom() {
  if (!messagesContainer.value) return
  messagesContainer.value.scrollTo({
    top: messagesContainer.value.scrollHeight,
    behavior: 'smooth'
  })
  userScrolledUp.value = false
  showScrollBtn.value = false
}

watch(
  () => {
    const msgs = props.messages
    if (!msgs.length) return 0
    return msgs.length * 100000 + (msgs[msgs.length - 1]?.content?.length || 0)
  },
  async () => {
    await nextTick()
    if (messagesContainer.value && !userScrolledUp.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  }
)

function handleSend(text, webSearch = false, kbEnabled = true) {
  emit('send', text, selectedModel.value, webSearch, kbEnabled)
}
</script>
