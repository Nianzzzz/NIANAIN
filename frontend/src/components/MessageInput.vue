<template>
  <div class="p-4 pb-6">
    <div class="max-w-3xl mx-auto">
      <!-- 输入框 -->
      <div class="relative rounded-2xl border border-zinc-300 dark:border-zinc-800 bg-zinc-100/80 dark:bg-zinc-900/80 backdrop-blur-md shadow-xl shadow-black/5 dark:shadow-black/20 focus-within:border-zinc-400 dark:focus-within:border-zinc-700 transition-all">
        <textarea
          ref="textareaRef"
          v-model="inputText"
          @keydown.enter.exact.prevent="handleSend"
          @keydown.shift.enter="handleNewLine"
          @compositionstart="isComposing = true"
          @compositionend="isComposing = false"
          :placeholder="placeholder"
          :disabled="disabled"
          rows="1"
          class="w-full px-4 pt-4 pb-12 bg-transparent resize-none max-h-48 min-h-[80px] focus:outline-none text-zinc-800 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-500 text-base"
        ></textarea>

        <!-- 底部工具栏（绝对定位在textarea底部） -->
        <div class="absolute bottom-2 left-3 right-3 flex items-center justify-between">
          <!-- 左侧工具按钮组 -->
          <div class="flex items-center gap-0.5">
            <!-- 上传文档（打开入库向导） -->
            <button @click="$emit('upload')" class="p-1.5 text-zinc-400 dark:text-zinc-500 hover:text-zinc-600 dark:hover:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-800 rounded-lg transition-colors" title="上传文档到知识库">
              <Upload class="w-4 h-4" />
            </button>

            <!-- 分割线 -->
            <span class="w-px h-4 bg-zinc-300 dark:bg-zinc-700 mx-1"></span>

            <!-- 知识库开关 -->
            <button @click="kbEnabled = !kbEnabled" class="flex items-center gap-1 px-2 py-1.5 rounded-lg text-xs transition-colors"
              :class="kbEnabled ? 'text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-900/20' : 'text-zinc-400 dark:text-zinc-500 hover:text-zinc-600 dark:hover:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-800'"
              title="知识库检索">
              <Database class="w-3.5 h-3.5" />
              <span>知识库</span>
            </button>

            <!-- 联网搜索开关（仅 Tavily 配置成功后显示） -->
            <button v-if="tavilyConfigured" @click="webSearchEnabled = !webSearchEnabled" class="flex items-center gap-1 px-2 py-1.5 rounded-lg text-xs transition-colors"
              :class="webSearchEnabled ? 'text-violet-600 dark:text-violet-400 bg-violet-50 dark:bg-violet-900/20' : 'text-zinc-400 dark:text-zinc-500 hover:text-zinc-600 dark:hover:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-800'"
              title="联网搜索">
              <Globe class="w-3.5 h-3.5" />
              <span>联网</span>
            </button>
          </div>

          <!-- 右侧：停止/发送按钮 -->
          <button
            v-if="isStreaming"
            @click="$emit('stop')"
            class="p-1.5 rounded-xl bg-red-600 text-white hover:bg-red-500 hover:scale-105 active:scale-95 shadow-lg shadow-red-600/30 transition-all"
            title="停止生成"
          >
            <Square class="w-4 h-4" />
          </button>
          <button
            v-else
            @click="handleSend"
            :disabled="!canSend || disabled"
            class="p-1.5 rounded-xl transition-all"
            :class="canSend && !disabled
              ? 'bg-violet-600 text-white hover:bg-violet-500 hover:scale-105 active:scale-95 shadow-lg shadow-violet-600/30'
              : 'bg-zinc-300 dark:bg-zinc-700 text-zinc-400 dark:text-zinc-500 cursor-not-allowed'"
          >
            <ArrowUp class="w-4 h-4" />
          </button>
        </div>
      </div>

      <!-- 提示文字 -->
      <div class="text-center mt-2 text-xs text-zinc-400 dark:text-zinc-600">
        Enter 发送 · Shift + Enter 换行
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { Upload, ArrowUp, Globe, Database, Square } from 'lucide-vue-next'
import { getTavilyStatus } from '../api'

const props = defineProps({
  modelValue: { type: String, default: '' },
  disabled: { type: Boolean, default: false },
  isStreaming: { type: Boolean, default: false },
  placeholder: { type: String, default: '输入您的问题...' }
})

const emit = defineEmits(['update:modelValue', 'send', 'stop', 'upload'])

const textareaRef = ref(null)
const isComposing = ref(false)
const webSearchEnabled = ref(localStorage.getItem('nianain_web_search') === 'true')
const kbEnabled = ref(localStorage.getItem('nianain_kb_enabled') === 'true')
const tavilyConfigured = ref(false)

async function loadTavilyStatus() {
  try {
    const status = await getTavilyStatus()
    tavilyConfigured.value = status.configured || false
  } catch {
    tavilyConfigured.value = false
  }
}

onMounted(() => {
  loadTavilyStatus()
  window.addEventListener('tavily-status-changed', loadTavilyStatus)
})

onUnmounted(() => {
  window.removeEventListener('tavily-status-changed', loadTavilyStatus)
})

watch(kbEnabled, (val) => {
  localStorage.setItem('nianain_kb_enabled', val)
})

watch(webSearchEnabled, (val) => {
  localStorage.setItem('nianain_web_search', val)
})

const inputText = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const canSend = computed(() => inputText.value.trim().length > 0)

watch(inputText, async () => {
  await nextTick()
  if (textareaRef.value) {
    const textarea = textareaRef.value
    if (isComposing.value) return
    const { selectionStart, selectionEnd } = textarea
    textarea.style.height = 'auto'
    textarea.style.height = Math.min(textarea.scrollHeight, 192) + 'px'
    textarea.setSelectionRange(selectionStart, selectionEnd)
  }
})

function handleSend() {
  if (!canSend.value || props.disabled) return
  emit('send', inputText.value.trim(), webSearchEnabled.value, kbEnabled.value)
  inputText.value = ''
  if (textareaRef.value) textareaRef.value.style.height = 'auto'
}

function handleNewLine() { /* Shift+Enter default */ }
</script>
