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

      <!-- 来源信息（仅 RAG 检索时显示） -->
      <div
        v-if="message.role === 'assistant' && message.sources && message.sources.length > 0 && message.intent !== 'chat'"
        class="mt-4 pt-3 border-t border-zinc-200 dark:border-zinc-800"
      >
        <div class="text-xs text-zinc-500 mb-2">参考来源：</div>
        <div class="flex flex-wrap gap-2">
          <div v-for="(source, idx) in message.sources" :key="idx" class="group relative">
            <button
              @click="expandedSourceIdx === idx ? expandedSourceIdx = -1 : expandedSourceIdx = idx"
              class="text-xs px-2.5 py-1 bg-zinc-200 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400 rounded-lg hover:bg-violet-100 dark:hover:bg-violet-900/30 hover:text-violet-700 dark:hover:text-violet-300 transition-colors"
            >
              {{ source.file_name || source.source || '文档' }}
            </button>
            <!-- 弹窗 -->
            <div
              v-if="expandedSourceIdx === idx"
              class="absolute bottom-full left-0 mb-2 w-72 bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xl p-4 z-20"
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
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { User, Bot, Brain, ChevronDown, Cpu, Copy, Check } from 'lucide-vue-next'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'

const props = defineProps({
  message: {
    type: Object,
    required: true
  },
  isLoading: {
    type: Boolean,
    default: false
  }
})

const isReasoningExpanded = ref(true)
const expandedSourceIdx = ref(-1)
const copied = ref(false)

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

// 初始化 markdown-it 并配置代码高亮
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

const renderedContent = computed(() => {
  if (!props.message.content) return ''
  return md.render(props.message.content)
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
    'deepseek-v3.2': 'DeepSeek-V3.2',
    'deepseek-ai/deepseek-v4-flash': 'DeepSeek-V4-Flash',
    'deepseek-ai/deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'z-ai/glm-5.1': 'GLM-5.1', 'moonshotai/kimi-k2-thinking': 'Kimi-K2-Thinking',
    'kimi-k2.5': 'Kimi-K2.5', 'minimax-2.7': 'MiniMax-2.7',
    'qwen3.5-122b-a10b': 'Qwen3.5-122B',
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
  background: #18181b !important;
  padding: 20px !important;
  border-radius: 16px !important;
  overflow-x: auto;
}

.markdown-body pre.hljs {
  margin: 20px 0;
}

.markdown-body p code {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 0.92em;
  background: rgba(139, 92, 246, 0.12);
  color: #a78bfa;
  font-weight: 500;
}

.markdown-body h1,
.markdown-body h2,
.markdown-body h3 {
  font-weight: 600;
  color: #f4f4f5;
  margin-top: 24px;
  margin-bottom: 12px;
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
  color: #a1a1aa;
}

.markdown-body a {
  color: #a78bfa;
  text-decoration: underline;
}

.markdown-body a:hover {
  color: #c4b5fd;
}

.markdown-body hr {
  border: none;
  border-top: 1px solid #27272a;
  margin: 24px 0;
}

.markdown-body table {
  width: 100%;
  border-collapse: collapse;
  margin: 16px 0;
}

.markdown-body th,
.markdown-body td {
  padding: 8px 12px;
  border: 1px solid #27272a;
  text-align: left;
}

.markdown-body th {
  background: #18181b;
}
</style>
