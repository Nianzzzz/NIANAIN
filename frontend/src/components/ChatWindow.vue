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

<!-- 顶部导航（右上角） -->
<div class="flex items-center gap-2 flex-shrink-0">
  <TopBar :active="activePanel" @open-kb="$emit('open-kb')" @open-notes="$emit('open-notes')" @open-settings="$emit('open-settings')" />
</div>
    </header>

    <!-- 消息列表（相对容器） -->
    <div class="flex-1 relative overflow-hidden">
      <!-- 可滚动区域 -->
      <div ref="messagesContainer" class="absolute inset-0 overflow-y-auto" @scroll="onScroll">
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
        <div v-else ref="messagesInner" class="py-8 max-w-4xl mx-auto w-full px-4">
          <div class="space-y-8">
            <div
              v-for="(msg, idx) in messages"
              :key="idx"
              :ref="el => { if (el) messageEls[idx] = el }"
            >
              <MessageBubble
                :message="msg"
                :is-loading="idx === messages.length - 1 && msg.role === 'assistant' && isLoading"
                :is-streaming="idx === messages.length - 1 && msg.role === 'assistant' && isStreaming"
                @suggestion-click="handleSend($event)"
              />
            </div>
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

      <!-- 消息导航点（固定在右侧，仅用户消息） -->
      <div
        v-if="showMessageNav && userMsgIndices.length > 1"
        class="absolute right-1 top-0 bottom-0 w-8 z-10 pointer-events-none"
      >
        <div class="h-full flex flex-col items-center justify-center gap-5 py-8">
          <button
            v-for="({ msg, idx }, i) in userMsgIndices"
            :key="idx"
            @click="scrollToMessage(idx)"
            class="pointer-events-auto rounded-full transition-all duration-200 hover:scale-150 group relative flex-shrink-0"
            :class="[
              visibleIdx === idx
                ? 'w-3.5 h-3.5 bg-violet-500 dark:bg-violet-400 opacity-100 ring-2 ring-violet-400/50 dark:ring-violet-500/50 ring-offset-1 ring-offset-white dark:ring-offset-zinc-900'
                : 'w-2.5 h-2.5 bg-violet-400 dark:bg-violet-500 opacity-50 hover:opacity-90'
            ]"
          >
            <span
              class="absolute right-full mr-3 top-1/2 -translate-y-1/2 px-2 py-1 bg-zinc-800 dark:bg-zinc-700 text-zinc-200 text-[10px] rounded-md opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap shadow-lg"
            >
              {{ msg.content?.slice(0, 60) }}
            </span>
          </button>
        </div>
      </div>
    </div>

    <!-- 输入框 -->
    <MessageInput
      v-model="inputText"
      :disabled="isLoading"
      :is-streaming="isStreaming"
      :placeholder="inputPlaceholder"
      @send="handleSend"
      @stop="$emit('stop')"
      @upload="(file) => $emit('upload', file)"
    />
  </div>
</template>

<script setup>
import { ref, watch, nextTick, reactive, computed, onBeforeUpdate, onMounted, onUnmounted } from 'vue'
import { Sparkles, PanelRight, ArrowDown } from 'lucide-vue-next'
import TopBar from './TopBar.vue'
import MessageBubble from './MessageBubble.vue'
import MessageInput from './MessageInput.vue'
import ModelSelector from './ModelSelector.vue'
const props = defineProps({
  title: { type: String, default: '新对话' },
  messages: { type: Array, default: () => [] },
  isLoading: { type: Boolean, default: false },
  isStreaming: { type: Boolean, default: false },
  lastResponseTime: { type: Number, default: null },
  inputPlaceholder: { type: String, default: '输入您的问题，Enter 发送...' },
  user: { type: Object, default: null },
  activePanel: { type: String, default: '' }
})

const emit = defineEmits(['send', 'stop', 'toggle-right-panel', 'logout', 'upload', 'open-kb', 'open-notes', 'open-settings', 'suggestion-click'])

const inputText = ref('')
const messagesContainer = ref(null)
const messagesInner = ref(null)
const selectedModel = ref(
  localStorage.getItem('nianain_selected_model') || localStorage.getItem('nianain_default_model') || 'qwen-max'
)

watch(selectedModel, (val) => {
  localStorage.setItem('nianain_selected_model', val)
})

// 消息导航点
const messageEls = reactive({})
const visibleIdx = ref(0)
const showMessageNav = ref(localStorage.getItem('nianain_show_message_nav') !== 'false')
let navScrolling = false

// 仅用户消息的索引列表
const userMsgIndices = computed(() =>
  props.messages
    .map((msg, idx) => ({ msg, idx }))
    .filter(({ msg }) => msg.role === 'user')
)

function onSettingsChanged(e) {
  if (e.detail && 'showMessageNav' in e.detail) {
    showMessageNav.value = e.detail.showMessageNav
  }
}

onMounted(() => window.addEventListener('settings-changed', onSettingsChanged))
onUnmounted(() => window.removeEventListener('settings-changed', onSettingsChanged))

onBeforeUpdate(() => {
  Object.keys(messageEls).forEach(k => { if (!props.messages[k]) delete messageEls[k] })
})

function scrollToMessage(idx) {
  const el = messageEls[idx]
  if (!el || !messagesContainer.value) return
  navScrolling = true
  visibleIdx.value = idx
  const container = messagesContainer.value
  const elRect = el.getBoundingClientRect()
  const containerRect = container.getBoundingClientRect()
  const scrollTarget = container.scrollTop + (elRect.top - containerRect.top) - 20
  container.scrollTo({ top: scrollTarget, behavior: 'smooth' })
  setTimeout(() => { navScrolling = false }, 800)
}

function updateVisibleIdx() {
  if (navScrolling || !messagesContainer.value || !props.messages.length) return
  const container = messagesContainer.value
  const containerRect = container.getBoundingClientRect()
  const viewportMid = containerRect.top + containerRect.height / 2

  for (let i = props.messages.length - 1; i >= 0; i--) {
    const el = messageEls[i]
    if (!el) continue
    const elRect = el.getBoundingClientRect()
    if (elRect.top <= viewportMid) {
      visibleIdx.value = i
      return
    }
  }
  visibleIdx.value = 0
}

const suggestions = [
  '什么是 RAG？',
  '解释一下 Transformer 架构',
  '如何优化 Prompt？',
  'LLM 微调有哪些方法？'
]

// 自动滚动到底部（仅在用户未手动上滚时）
const showScrollBtn = ref(false)
const userScrolledUp = ref(false)
const isAutoScrolling = ref(false)
const userDismissedBtn = ref(false) // 用户点击过按钮后抑制提示

function onScroll() {
  if (!messagesContainer.value || isAutoScrolling.value) return
  const el = messagesContainer.value
  const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  userScrolledUp.value = distFromBottom > 80
  // 生成中不显示按钮；用户手动滚到底部也隐藏
  if (!userScrolledUp.value) {
    showScrollBtn.value = false
    userDismissedBtn.value = false
  }
  updateVisibleIdx()
}

function scrollToBottom() {
  if (!messagesContainer.value) return
  isAutoScrolling.value = true
  messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  userScrolledUp.value = false
  showScrollBtn.value = false
  userDismissedBtn.value = true
  requestAnimationFrame(() => { isAutoScrolling.value = false })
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
      isAutoScrolling.value = true
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
      requestAnimationFrame(() => { isAutoScrolling.value = false })
    }
  }
)

function handleSend(text, webSearch = false, kbEnabled = false) {
  userScrolledUp.value = false
  showScrollBtn.value = false
  userDismissedBtn.value = false
  emit('send', text, selectedModel.value, webSearch, kbEnabled)
  nextTick(() => scrollToBottom())
}

// 开始加载时强制滚到底部
watch(() => props.isLoading, (val) => {
  if (val) {
    userScrolledUp.value = false
    showScrollBtn.value = false
    userDismissedBtn.value = false
    nextTick(() => scrollToBottom())
  }
})

// 生成完毕时：如果用户在上方阅读，显示按钮提醒内容已生成
watch(() => props.isLoading, (val) => {
  if (!val && messagesContainer.value) {
    nextTick(() => {
      const el = messagesContainer.value
      if (!el) return
      const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
      if (distFromBottom > 80) {
        showScrollBtn.value = true
        userDismissedBtn.value = false
      }
    })
  }
})
</script>

<style scoped>
.scrollbar-none::-webkit-scrollbar { display: none; }
.scrollbar-none { -ms-overflow-style: none; scrollbar-width: none; }
</style>
