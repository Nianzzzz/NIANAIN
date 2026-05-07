<template>
  <div
    class="flex gap-4 animate-fade-in-up"
    :class="message.role === 'user' ? 'flex-row-reverse' : ''"
  >
    <!-- 头像 -->
    <div
      class="w-8 h-8 rounded-xl flex-shrink-0 flex items-center justify-center flex-shrink-0"
      :class="message.role === 'user' ? 'bg-zinc-300 dark:bg-zinc-700' : 'bg-gradient-to-br from-violet-600 to-purple-600'"
    >
      <User v-if="message.role === 'user'" class="w-4 h-4 text-zinc-300" />
      <Bot v-else class="w-4 h-4 text-white" />
    </div>

    <!-- 消息内容 -->
    <div
      class="max-w-[80%] rounded-2xl px-5 py-4"
      :class="message.role === 'user'
        ? 'bg-zinc-200 dark:bg-zinc-800 rounded-2xl text-zinc-800 dark:text-zinc-100'
        : 'bg-transparent text-zinc-700 dark:text-zinc-200'"
    >
      <!-- 加载动画（仅在无内容时显示） -->
      <div v-if="isLoading && !message.content && message.role === 'assistant'" class="flex items-center gap-1.5 py-1">
        <span class="w-1.5 h-1.5 bg-zinc-500 rounded-full animate-bounce" style="animation-delay: 0ms"></span>
        <span class="w-1.5 h-1.5 bg-zinc-500 rounded-full animate-bounce" style="animation-delay: 150ms"></span>
        <span class="w-1.5 h-1.5 bg-zinc-500 rounded-full animate-bounce" style="animation-delay: 300ms"></span>
      </div>

      <!-- 消息内容 -->
      <div v-if="message.content || !isLoading || message.role === 'user'">
        <!-- 推理过程（思考中） -->
        <div
          v-if="message.reasoning_content && message.role === 'assistant'"
          class="mb-4"
        >
          <button
            @click="isReasoningExpanded = !isReasoningExpanded"
            class="flex items-center gap-2 text-xs text-zinc-500 hover:text-zinc-400 transition-colors mb-2"
          >
            <Brain class="w-3.5 h-3.5" />
            <span>思考过程</span>
            <ChevronDown
              class="w-3.5 h-3.5 transition-transform"
              :class="{ 'rotate-180': isReasoningExpanded }"
            />
          </button>
          <div
            v-show="isReasoningExpanded"
            class="bg-zinc-100 dark:bg-zinc-900/80 border border-zinc-200 dark:border-zinc-800 rounded-xl p-4 text-sm text-zinc-500 leading-relaxed"
          >
            <div class="markdown-body" v-html="renderedReasoning"></div>
          </div>
        </div>

        <!-- 主内容 -->
        <div class="markdown-body" v-html="renderedContent"></div>
      </div>

      <!-- 来源信息（有来源就显示） -->
      <div
        v-if="message.role === 'assistant' && message.sources && message.sources.length > 0"
        class="mt-4 pt-3 border-t border-zinc-200 dark:border-zinc-800"
      >
        <div class="flex items-center gap-2 mb-2">
          <span class="text-xs text-zinc-500">参考来源</span>
          <span v-if="message.intent === 'rag'" class="text-[10px] px-1.5 py-0.5 bg-violet-100 dark:bg-violet-900/30 text-violet-600 dark:text-violet-400 rounded-full">知识库检索</span>
          <span v-else-if="hasWebSource" class="text-[10px] px-1.5 py-0.5 bg-cyan-100 dark:bg-cyan-900/30 text-cyan-600 dark:text-cyan-400 rounded-full">联网搜索</span>
        </div>
        <div class="flex flex-wrap gap-2">
          <div v-for="(source, idx) in message.sources" :key="idx" class="group relative">
            <button
              @click.stop="expandedSourceIdx === idx ? expandedSourceIdx = -1 : expandedSourceIdx = idx"
              class="text-xs px-2.5 py-1 rounded-lg transition-colors"
              :class="source.type === 'web'
                ? 'bg-cyan-50 dark:bg-cyan-900/20 text-cyan-600 dark:text-cyan-400 hover:bg-cyan-100 dark:hover:bg-cyan-900/30'
                : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400 hover:bg-violet-100 dark:hover:bg-violet-900/30 hover:text-violet-700 dark:hover:text-violet-300'"
            >
              <Globe v-if="source.type === 'web'" class="w-3 h-3 inline mr-1" />
              {{ source.file_name || source.source || '文档' }}
            </button>
            <div
              v-if="expandedSourceIdx === idx"
              class="absolute bottom-full left-0 mb-2 w-80 bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xl p-4 z-20"
              @click.stop
            >
              <div class="text-xs text-zinc-400 mb-1 truncate">{{ source.file_path || source.source || '' }}</div>
              <div class="text-sm text-zinc-700 dark:text-zinc-300 leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">{{ source.chunk_text || source.parent_text || '（无预览内容）' }}</div>
              <div v-if="source.score" class="text-xs text-zinc-400 mt-2">相似度: {{ (source.score * 100).toFixed(1) }}%</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 模型信息 + 复制按钮 -->
      <div
        v-if="message.role === 'assistant' && message.model_used"
        class="mt-3 flex items-center gap-3 text-xs text-zinc-400 dark:text-zinc-600"
      >
        <div class="flex items-center gap-2" translate="no">
          <Cpu class="w-3 h-3" />
          <span>{{ formatModelName(message.model_used) }}</span>
          <span v-if="message.tokens_used">· {{ message.tokens_used }} tokens</span>
        </div>
        <button
          v-if="message.content"
          @click="copyContent"
          class="inline-flex items-center gap-1 px-2 py-0.5 bg-zinc-200 dark:bg-zinc-800 rounded-md hover:bg-zinc-300 dark:hover:bg-zinc-700 transition-colors"
        >
          <Check v-if="copied" class="w-3 h-3 text-emerald-500" />
          <Copy v-else class="w-3 h-3" />
          <span>{{ copied ? '已复制' : '复制' }}</span>
        </button>
      </div>

      <!-- 后续学习建议 -->
      <div
        v-if="message.role === 'assistant' && !isStreaming && message.suggestions?.length"
        class="mt-3 flex flex-wrap gap-2"
      >
        <button
          v-for="(s, i) in message.suggestions"
          :key="i"
          @click="emit('suggestion-click', s)"
          class="text-xs px-3 py-1.5 bg-violet-50 dark:bg-violet-900/20 text-violet-600 dark:text-violet-400 rounded-full border border-violet-200 dark:border-violet-800 hover:bg-violet-100 dark:hover:bg-violet-900/40 transition-colors cursor-pointer"
        >
          {{ s }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { User, Bot, Brain, ChevronDown, Cpu, Copy, Check, Globe } from 'lucide-vue-next'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import texmath from 'markdown-it-texmath'

const props = defineProps({
  message: {
    type: Object,
    required: true
  },
  isLoading: {
    type: Boolean,
    default: false
  },
  isStreaming: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['suggestion-click'])

const isReasoningExpanded = ref(true)
const expandedSourceIdx = ref(-1)

const hasWebSource = computed(() => {
  return message.sources?.some(s => s.type === 'web')
})
const copied = ref(false)

// 点击外部关闭来源弹窗
function onDocClick() {
  expandedSourceIdx.value = -1
}
onMounted(() => document.addEventListener('click', onDocClick))
onUnmounted(() => document.removeEventListener('click', onDocClick))

async function copyContent() {
  try {
    await navigator.clipboard.writeText(props.message.content)
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  } catch {
    const ta = document.createElement('textarea')
    ta.value = props.message.content
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    document.body.removeChild(ta)
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  }
}

// 初始化 markdown-it 并配置代码高亮 + 数学公式
const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true,
  highlight: function (str, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        const highlighted = hljs.highlight(str, { language: lang, ignoreIllegals: true }).value
        return `<div class="relative group">
          <div class="absolute top-2 right-2 text-xs text-zinc-500 uppercase tracking-wider opacity-0 group-hover:opacity-100 transition-opacity">${lang}</div>
          <pre class="hljs rounded-xl"><code>${highlighted}</code></pre>
        </div>`
      } catch (__) {}
    }
    return `<pre class="hljs rounded-xl"><code>${md.utils.escapeHtml(str)}</code></pre>`
  }
})

// 配置 KaTeX 数学公式渲染
md.use(texmath, {
  engine: katex,
  delimiters: ['dollars', 'fences', 'brackets'],
  katexOptions: {
    throwOnError: false,
    strict: false,
    output: 'html'
  }
})

// 流式阶段节流渲染 markdown：每 100ms 最多渲染一次
const renderedContent = ref('')
let renderTimer = null

// 将 [1] [2] 等引用转为带悬浮提示的元素
function attachSourceRefs(html) {
  const sources = props.message.sources
  if (!sources || !sources.length) return html
  return html.replace(/\[(\d+)\]/g, (match, num) => {
    const idx = parseInt(num) - 1
    const src = sources[idx]
    if (!src) return match
    const url = src.source || src.file_path || ''
    const title = src.file_name || src.title || '来源'
    if (!url) return match
    return `<a class="source-ref" href="${url}" target="_blank" rel="noopener noreferrer" title="${title}">[${num}]</a>`
  })
}

function doRender() {
  const raw = props.message.content ? md.render(props.message.content) : ''
  renderedContent.value = props.message.sources?.length ? attachSourceRefs(raw) : raw
}

watch(() => props.message.content, () => {
  if (props.isStreaming) {
    if (renderTimer) return
    renderTimer = setTimeout(() => {
      renderTimer = null
      doRender()
    }, 100)
  } else {
    doRender()
  }
}, { immediate: true })

// 流式结束时做一次最终渲染
watch(() => props.isStreaming, (val) => {
  if (!val) {
    if (renderTimer) { clearTimeout(renderTimer); renderTimer = null }
    doRender()
  }
})

const renderedReasoning = computed(() => {
  if (!props.message.reasoning_content) return ''
  return md.render(props.message.reasoning_content)
})

// 格式化模型名称
function formatModelName(model) {
  const nameMap = {
    'qwen-max': 'Qwen-Max', 'qwen3-max': 'Qwen3-Max',
    'qwen3.5-flash': 'Qwen3.5-Flash', 'qwen3.5-plus': 'Qwen3.5-Plus',
    'qwen-turbo': 'Qwen-Turbo', 'qwen-plus': 'Qwen-Plus', 'qwen-long': 'Qwen-Long',
    'deepseek-chat': 'DeepSeek-Chat', 'deepseek-reasoner': 'DeepSeek-Reasoner',
    'deepseek-v4-flash': 'DeepSeek-V4-Flash', 'deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'deepseek-ai/deepseek-v4-flash': 'DeepSeek-V4-Flash (NIM)',
    'deepseek-ai/deepseek-v4-pro': 'DeepSeek-V4-Pro (NIM)',
    'deepseek-ai/deepseek-v3.2': 'DeepSeek-V3.2 (NIM)',
    'qwen/qwen3.5-122b-a10b': 'Qwen3.5-122B',
    'qwen/qwen3.5-397b-a17b': 'Qwen3.5-397B',
    'z-ai/glm-5.1': 'GLM-5.1', 'z-ai/glm4.7': 'GLM-4.7',
    'minimaxai/minimax-m2.7': 'MiniMax-M2.7', 'minimaxai/minimax-m2.5': 'MiniMax-M2.5',
    'moonshotai/kimi-k2.5': 'Kimi-K2.5', 'moonshotai/kimi-k2-thinking': 'Kimi-K2-Thinking',
    'openai/gpt-oss-20b': 'GPT-OSS-20B',
    'nvidia/llama-3.1-nemotron-70b-instruct': 'Llama-3.1-Nemotron',
    'cache': 'Cache', 'faq': 'FAQ', 'rule': 'Rule'
  }
  return nameMap[model] || model
}
</script>

<style>
@keyframes fade-in-up {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.animate-fade-in-up {
  animation: fade-in-up 0.3s ease-out;
}

.hljs {
  background: #f4f4f5 !important;
  padding: 20px !important;
  border-radius: 16px !important;
  overflow-x: auto;
}

.dark .hljs {
  background: #18181b !important;
}

.markdown-body pre.hljs {
  margin: 20px 0;
}

.markdown-body p code {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 0.92em;
  background: rgba(139, 92, 246, 0.1);
  color: #7c3aed;
  font-weight: 500;
}

.dark .markdown-body p code {
  background: rgba(139, 92, 246, 0.12);
  color: #a78bfa;
}

.markdown-body h1,
.markdown-body h2,
.markdown-body h3 {
  font-weight: 600;
  color: #27272a;
  margin-top: 24px;
  margin-bottom: 12px;
}

.dark .markdown-body h1,
.dark .markdown-body h2,
.dark .markdown-body h3 {
  color: #f4f4f5;
}

.markdown-body p {
  margin: 12px 0;
}

.markdown-body ul,
.markdown-body ol {
  padding-left: 24px;
  margin: 12px 0;
}

.markdown-body li {
  margin: 6px 0;
}

.markdown-body blockquote {
  border-left: 3px solid #8b5cf6;
  padding-left: 16px;
  margin: 12px 0;
  color: #71717a;
}

.dark .markdown-body blockquote {
  color: #a1a1aa;
}

.markdown-body a {
  color: #7c3aed;
  text-decoration: underline;
}

.dark .markdown-body a {
  color: #a78bfa;
}

.markdown-body a:hover {
  color: #6d28d9;
}

.dark .markdown-body a:hover {
  color: #c4b5fd;
}

.markdown-body hr {
  border: none;
  border-top: 1px solid #e4e4e7;
  margin: 24px 0;
}

.dark .markdown-body hr {
  border-top-color: #27272a;
}

.markdown-body table {
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
}

.markdown-body th,
.markdown-body td {
  padding: 8px 12px;
  border: 1px solid #e4e4e7;
  text-align: left;
}

.dark .markdown-body th,
.dark .markdown-body td {
  border-color: #27272a;
}

.markdown-body th {
  background: #f4f4f5;
}

.dark .markdown-body th {
  background: #18181b;
}

/* 数学公式样式 */
.markdown-body .katex-display {
  margin: 16px 0;
  overflow-x: auto;
  overflow-y: hidden;
  padding: 8px 0;
}

.markdown-body .katex {
  font-size: 1.1em;
  color: #27272a !important;
}

.markdown-body .katex .mathnormal,
.markdown-body .katex .mathit,
.markdown-body .katex .mathrm,
.markdown-body .katex .mord,
.markdown-body .katex .mbin,
.markdown-body .katex .mrel,
.markdown-body .katex .mopen,
.markdown-body .katex .mclose,
.markdown-body .katex .mpunct,
.markdown-body .katex .minner {
  color: #27272a !important;
}

.dark .markdown-body .katex,
.dark .markdown-body .katex .mathnormal,
.dark .markdown-body .katex .mathit,
.dark .markdown-body .katex .mathrm,
.dark .markdown-body .katex .mord,
.dark .markdown-body .katex .mbin,
.dark .markdown-body .katex .mrel,
.dark .markdown-body .katex .mopen,
.dark .markdown-body .katex .mclose,
.dark .markdown-body .katex .mpunct,
.dark .markdown-body .katex .minner {
  color: #e4e4e7 !important;
}

.markdown-body .katex-display > .katex {
  font-size: 1.2em;
}

.markdown-body .katex-error {
  color: #ef4444;
  font-size: 0.9em;
}

.dark .markdown-body .katex-error {
  color: #f87171;
}

/* 来源引用样式 */
.source-ref {
  display: inline;
  font-size: 0.7em;
  vertical-align: super;
  color: #7c3aed;
  cursor: pointer;
  font-weight: 600;
  padding: 0 1px;
  border-bottom: 1px dotted #7c3aed;
  text-decoration: none;
}

.dark .source-ref {
  color: #a78bfa;
  border-bottom-color: #a78bfa;
}

.source-ref:hover {
  color: #6d28d9;
  background: rgba(139, 92, 246, 0.1);
  border-radius: 3px;
  text-decoration: none;
}

.dark .source-ref:hover {
  color: #c4b5fd;
  background: rgba(139, 92, 246, 0.15);
}
</style>
