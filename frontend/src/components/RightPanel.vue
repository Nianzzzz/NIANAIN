<template>
  <Transition name="panel-slide">
    <aside v-if="visible" class="relative w-[380px] h-full bg-white dark:bg-zinc-950 border-l border-zinc-200 dark:border-zinc-800 flex flex-col flex-shrink-0">
      <!-- 收起按钮 -->
      <button @click="$emit('close')" class="absolute -left-3 top-4 w-6 h-6 bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-full flex items-center justify-center shadow-sm hover:shadow-md hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-all z-10 group" title="收起侧边栏">
        <ChevronRight class="w-3.5 h-3.5 text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300 transition-colors" />
      </button>

      <!-- 标题 -->
      <div class="flex items-center gap-2 px-5 py-4 border-b border-zinc-200 dark:border-zinc-800">
        <Database class="w-4 h-4 text-violet-500" />
        <span class="text-sm font-semibold text-zinc-700 dark:text-zinc-200">知识库</span>
      </div>

      <!-- 上传区域 -->
      <div class="p-4 border-b border-zinc-200 dark:border-zinc-800">
        <button
          @click="$emit('upload-doc')"
          class="w-full flex flex-col items-center justify-center gap-2 p-6 border-2 border-dashed border-zinc-300 dark:border-zinc-700 rounded-xl cursor-pointer hover:border-violet-600/50 hover:bg-violet-50 dark:hover:bg-violet-600/5 transition-all"
        >
          <Upload class="w-8 h-8 text-zinc-400 dark:text-zinc-500" />
          <span class="text-sm text-zinc-500 dark:text-zinc-400">点击打开文档入库向导</span>
          <span class="text-xs text-zinc-400 dark:text-zinc-600">支持 .md .txt .pdf .docx</span>
        </button>
      </div>

      <!-- 检索模型设置 -->
      <div class="px-4 py-3 border-b border-zinc-200 dark:border-zinc-800">
        <button @click="showRetrievalModel = !showRetrievalModel" class="w-full flex items-center justify-between text-xs font-medium text-zinc-500 dark:text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-300 transition-colors">
          <span class="flex items-center gap-1.5">
            <Settings class="w-3.5 h-3.5" />
            检索模型设置
          </span>
          <ChevronRight class="w-3 h-3 transition-transform" :class="{ 'rotate-90': showRetrievalModel }" />
        </button>
        <div v-if="showRetrievalModel" class="mt-3 space-y-2">
          <p class="text-[11px] text-zinc-400 dark:text-zinc-500">选择知识库检索使用的 Embedding 模型：</p>
          <div v-if="retrievalModels.length > 0" class="space-y-1 max-h-32 overflow-y-auto">
            <button
              v-for="m in retrievalModels"
              :key="m.id"
              @click="setRetrievalModel(m.id)"
              class="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-xs transition-all text-left"
              :class="m.id === currentRetrievalModel
                ? 'bg-violet-50 dark:bg-violet-600/20 text-violet-700 dark:text-violet-300 border border-violet-300 dark:border-violet-600/30'
                : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800'"
            >
              <Cloud class="w-3.5 h-3.5 flex-shrink-0" :class="m.id === currentRetrievalModel ? 'text-violet-500' : 'text-zinc-400'" />
              <span class="truncate flex-1">{{ m.id }}</span>
              <Check v-if="m.id === currentRetrievalModel" class="w-3.5 h-3.5 text-violet-500 flex-shrink-0" />
            </button>
          </div>
          <div v-else class="text-xs text-zinc-400 dark:text-zinc-500 py-2">
            暂无可用模型，请先在设置中配置
          </div>
          <p v-if="currentRetrievalModel" class="text-[10px] text-zinc-400 dark:text-zinc-600">
            当前: {{ currentRetrievalModel }}
          </p>
          
          <div class="mt-3 pt-3 border-t border-zinc-200 dark:border-zinc-800">
            <p class="text-[11px] text-zinc-400 dark:text-zinc-500 mb-2">选择检索模式：</p>
            <select 
              v-model="currentRetrievalMode" 
              @change="saveRetrievalMode"
              class="w-full px-2.5 py-1.5 text-xs bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 rounded-lg text-zinc-700 dark:text-zinc-300 focus:outline-none focus:ring-2 focus:ring-violet-600"
            >
              <option value="hybrid">混合检索（推荐）</option>
              <option value="dense">向量检索（语义）</option>
              <option value="sparse">关键词检索（BM25）</option>
            </select>
          </div>
        </div>
      </div>

      <!-- 文档列表 -->
      <div class="flex-1 overflow-y-auto">
        <div class="px-4 py-3 text-xs font-medium text-zinc-500 uppercase tracking-wider">
          已上传文档 ({{ docs.length }})
        </div>
        <div v-if="docs.length === 0" class="px-4 py-8 text-sm text-zinc-400 dark:text-zinc-600 text-center">
          暂无文档，请上传
        </div>
        <div v-else class="px-2 space-y-1">
          <div
            v-for="doc in docs"
            :key="doc.id || doc.name"
            class="group"
          >
            <div
              class="flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-all cursor-pointer"
              @click="openChunkViewer(doc)"
            >
              <FileText class="w-4 h-4 text-zinc-500 flex-shrink-0" />
              <div class="flex-1 min-w-0">
                <p class="text-sm text-zinc-700 dark:text-zinc-300 truncate">{{ doc.title || doc.name || doc.filename }}</p>
                <p class="text-xs text-zinc-400 dark:text-zinc-600">
                  {{ formatDocSize(doc.file_size || doc.size) }} · {{ formatDocTime(doc.created_at) }}
                  <span v-if="doc.status === 'failed'" class="text-red-400 ml-1" :title="doc.error_message">· 导入失败</span>
                  <span v-else-if="doc.status === 'completed'" class="text-emerald-500 ml-1">· {{ doc.chunk_count || 0 }} 块</span>
                  <span v-else-if="doc.status === 'pending' || doc.status === 'processing'" class="text-amber-400 ml-1">· 处理中</span>
                  <span v-if="doc.embedding_model" class="ml-1 px-1.5 py-0.5 text-[10px] rounded bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400" :title="'切块使用: ' + doc.embedding_model">{{ formatEmbeddingModel(doc.embedding_model) }}</span>
                </p>
              </div>
              <button
                @click.stop="handleDeleteDoc(doc)"
                class="p-1 text-zinc-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all"
              >
                <Trash2 class="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- 分块查看弹窗 -->
      <Teleport to="body">
        <Transition name="modal">
          <div v-if="chunkViewerOpen" class="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[60]" @click.self="chunkViewerOpen = false">
            <div class="bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-2xl w-full max-w-3xl max-h-[80vh] overflow-hidden shadow-2xl">
              <div class="flex items-center justify-between px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
                <div>
                  <h3 class="text-base font-semibold text-zinc-800 dark:text-zinc-100">{{ chunkViewerDoc?.title || '文档分块' }}</h3>
                  <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-0.5">共 {{ chunkViewerData?.total || 0 }} 个分块</p>
                </div>
                <div class="flex items-center gap-2">
                  <button
                    @click="viewMode = 'markdown'"
                    class="px-3 py-1.5 text-xs rounded-lg transition-all"
                    :class="viewMode === 'markdown' ? 'bg-violet-600 text-white' : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300'"
                  >
                    Markdown
                  </button>
                  <button
                    @click="viewMode = 'raw'"
                    class="px-3 py-1.5 text-xs rounded-lg transition-all"
                    :class="viewMode === 'raw' ? 'bg-violet-600 text-white' : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300'"
                  >
                    原文
                  </button>
                </div>
                <button @click="chunkViewerOpen = false" class="p-1.5 text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 rounded-lg transition-colors">
                  <X class="w-5 h-5" />
                </button>
              </div>
              <div class="overflow-y-auto max-h-[calc(80vh-80px)] p-6">
                <div v-if="chunkViewerLoading" class="flex items-center justify-center py-12">
                  <Loader2 class="w-6 h-6 animate-spin text-violet-500" />
                </div>
                <div v-else-if="chunkViewerData?.error" class="text-center py-12 text-red-400">{{ chunkViewerData.error }}</div>
                <div v-else-if="!chunkViewerData?.items?.length" class="text-center py-12 text-zinc-400">暂无分块数据</div>
                <div v-else class="space-y-4">
                  <!-- 连贯展示，像 Markdown 笔记一样 -->
                  <div v-if="viewMode === 'markdown'" class="prose prose-sm dark:prose-invert max-w-none">
                    <div v-html="renderMarkdown(chunkViewerData.items.map(c => c.text).join('\n\n---\n\n'))"></div>
                  </div>
                  <p v-else class="text-sm text-zinc-700 dark:text-zinc-300 leading-relaxed whitespace-pre-wrap">{{ chunkViewerData.items.map(c => c.text).join('\n\n') }}</p>
                </div>
              </div>
            </div>
          </div>
        </Transition>
      </Teleport>
    </aside>
  </Transition>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { Upload, FileText, Trash2, ChevronRight, Database, Settings, Check, Cloud, X, Loader2 } from 'lucide-vue-next'
import { listDocuments, getDocumentChunks, deleteDocument, getAvailableModels, getKbConfig, setKbConfig } from '../api'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'
import 'highlight.js/styles/github-dark.min.css'

const md = new MarkdownIt({
  highlight: function (str, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return hljs.highlight(str, { language: lang }).value;
      } catch (__) {}
    }
    return '';
  }
})

function renderMarkdown(text) {
  return md.render(text);
}

const props = defineProps({
  visible: { type: Boolean, default: false },
  user: { type: Object, default: null }
})

const emit = defineEmits(['close', 'upload-doc'])

const docs = ref([])

// 分块查看弹窗
const chunkViewerOpen = ref(false)
const chunkViewerDoc = ref(null)
const chunkViewerData = ref(null)
const chunkViewerLoading = ref(false)
const viewMode = ref('markdown')

// 检索模型
const showRetrievalModel = ref(false)
const retrievalModels = ref([])
const currentRetrievalModel = ref(localStorage.getItem('nianain_retrieval_model') || '')

// 检索模式
const currentRetrievalMode = ref(localStorage.getItem('nianain_retrieval_mode') || 'hybrid')

async function loadDocs() {
  try {
    const result = await listDocuments()
    docs.value = result.documents || result || []
  } catch {
    docs.value = []
  }
}

// 监听知识库文档变更事件
function onKbDocumentsChanged() {
  loadDocs()
}

onMounted(() => {
  window.addEventListener('kb-documents-changed', onKbDocumentsChanged)
})

onUnmounted(() => {
  window.removeEventListener('kb-documents-changed', onKbDocumentsChanged)
})

async function openChunkViewer(doc) {
  chunkViewerDoc.value = doc
  chunkViewerOpen.value = true
  chunkViewerLoading.value = true
  chunkViewerData.value = null
  try {
    const result = await getDocumentChunks(doc.id)
    chunkViewerData.value = result.chunks || { items: [], total: 0 }
  } catch {
    chunkViewerData.value = { items: [], total: 0, error: '加载失败' }
  } finally {
    chunkViewerLoading.value = false
  }
}

async function handleDeleteDoc(doc) {
  if (!confirm(`确认删除 "${doc.title || doc.name || doc.filename}"？`)) return
  try {
    await deleteDocument(doc.id)
    docs.value = docs.value.filter(d => d.id !== doc.id)
  } catch {
    console.error('删除失败')
  }
}

async function loadRetrievalModels() {
  try {
    const res = await getAvailableModels('embedding')
    const grouped = res.models || {}
    const flat = []
    if (typeof grouped === 'object' && !Array.isArray(grouped)) {
      for (const [provider, models] of Object.entries(grouped)) {
        for (const id of models) {
          flat.push({ id, provider })
        }
      }
    }
    retrievalModels.value = flat
    
    // 优先从后端 KB 配置读取当前 embedding 模型
    if (!currentRetrievalModel.value) {
      try {
        const kbConfig = await getKbConfig()
        if (kbConfig.config && kbConfig.config.embedding_model) {
          currentRetrievalModel.value = kbConfig.config.embedding_model
          localStorage.setItem('nianain_retrieval_model', kbConfig.config.embedding_model)
        }
      } catch (e) {
        console.warn('读取 KB 配置失败:', e)
      }
    }
    
    // 如果仍然没有选择，默认选择第一个
    if (!currentRetrievalModel.value && flat.length > 0) {
      currentRetrievalModel.value = flat[0].id
      localStorage.setItem('nianain_retrieval_model', flat[0].id)
      // 自动保存到后端 KB 配置
      await saveRetrievalModelToBackend(flat[0].id)
    }
  } catch (e) {
    console.error('加载 embedding 模型列表失败:', e)
    retrievalModels.value = []
  }
}

async function saveRetrievalModelToBackend(modelId) {
  try {
    await setKbConfig({ embedding_model: modelId })
  } catch (e) {
    console.error('保存 embedding 模型配置失败:', e)
  }
}

async function saveRetrievalMode() {
  localStorage.setItem('nianain_retrieval_mode', currentRetrievalMode.value)
  try {
    await updateSettings({ retrieval_retrieval_mode: currentRetrievalMode.value })
    console.log('检索模式已保存:', currentRetrievalMode.value)
  } catch (e) {
    console.error('保存检索模式失败:', e)
  }
}

async function setRetrievalModel(modelId) {
  currentRetrievalModel.value = modelId
  localStorage.setItem('nianain_retrieval_model', modelId)
  // 保存到后端 KB 配置
  await saveRetrievalModelToBackend(modelId)
  window.dispatchEvent(new CustomEvent('retrieval-model-changed', { detail: { model: modelId } }))
}

function formatDocSize(bytes) {
  if (!bytes) return ''
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function formatDocTime(t) {
  if (!t) return ''
  const d = new Date(t)
  return `${d.getMonth()+1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2,'0')}`
}

function formatEmbeddingModel(model) {
  if (!model) return ''
  // 缩短显示：text-embedding-v3 → v3, bge-m3 → bge-m3
  const parts = model.split('/')
  const name = parts[parts.length - 1]
  if (name.startsWith('text-embedding-')) return name.replace('text-embedding-', '')
  return name
}

watch(() => props.visible, (val) => {
  if (val) {
    loadDocs()
    loadRetrievalModels()
  }
})

onMounted(() => {
  window.addEventListener('kb-documents-changed', loadDocs)
})

onUnmounted(() => {
  window.removeEventListener('kb-documents-changed', loadDocs)
})
</script>

<style scoped>
.panel-slide-enter-active,
.panel-slide-leave-active {
  transition: all 0.25s ease;
}
.panel-slide-enter-from,
.panel-slide-leave-to {
  margin-right: -380px;
  opacity: 0;
}
.modal-enter-active, .modal-leave-active {
  transition: all 0.2s ease;
}
.modal-enter-from, .modal-leave-to {
  opacity: 0;
}
.modal-enter-active > div, .modal-leave-active > div {
  transition: all 0.2s ease;
}
.modal-enter-from > div {
  transform: scale(0.95) translateY(10px);
  opacity: 0;
}
.modal-leave-to > div {
  transform: scale(0.95) translateY(10px);
  opacity: 0;
}

.prose {
  max-width: 100%;
}

:deep(.prose h1), :deep(.prose h2), :deep(.prose h3), :deep(.prose h4), :deep(.prose h5), :deep(.prose h6) {
  margin-top: 1rem;
  margin-bottom: 0.5rem;
  font-weight: 600;
  line-height: 1.3;
  color: var(--text-primary, #27272a);
}

:deep(.prose h1) {
  font-size: 1.5rem;
}
:deep(.prose h2) {
  font-size: 1.25rem;
}
:deep(.prose h3) {
  font-size: 1.125rem;
}

:deep(.prose p) {
  margin-bottom: 0.75rem;
  line-height: 1.6;
  color: var(--text-primary, #27272a);
}

:deep(.prose ul), :deep(.prose ol) {
  padding-left: 1.5rem;
  margin-bottom: 0.75rem;
  color: var(--text-primary, #27272a);
}

:deep(.prose li) {
  margin-bottom: 0.25rem;
}

:deep(.prose code) {
  background: rgba(0,0,0,0.05);
  padding: 0.125rem 0.25rem;
  border-radius: 0.25rem;
  font-family: monospace;
  font-size: 0.875rem;
  color: #dc2626;
}

:deep(.prose pre) {
  padding: 1rem;
  border-radius: 0.5rem;
  overflow-x: auto;
  background: #1e1e1e;
  margin-bottom: 0.75rem;
}

:deep(.prose pre code) {
  background: transparent;
  padding: 0;
  color: inherit;
}

:deep(.dark .prose h1), :deep(.dark .prose h2), :deep(.dark .prose h3), :deep(.dark .prose h4), :deep(.dark .prose h5), :deep(.dark .prose h6), 
:deep(.dark .prose p), :deep(.dark .prose ul), :deep(.dark .prose ol), :deep(.dark .prose li) {
  color: #fafafa;
}

:deep(.dark .prose code) {
  background: rgba(255,255,255,0.1);
  color: #fca5a5;
}

:deep(.dark .prose pre) {
  background: #27272a;
}

:deep(.prose pre code) {
  background: transparent;
  padding: 0;
  color: #d4d4d4;
}

:deep(.prose blockquote) {
  border-left: 4px solid #8b5cf6;
  padding-left: 1rem;
  margin-left: 0;
  color: #6b7280;
}

:deep(.prose table) {
  width: 100%;
  border-collapse: collapse;
  margin-bottom: 0.75rem;
}

:deep(.prose th), :deep(.prose td) {
  border: 1px solid #e5e7eb;
  padding: 0.5rem 0.75rem;
  text-align: left;
}

:deep(.prose th) {
  background: #f9fafb;
  font-weight: 600;
}

:deep(.dark .prose th) {
  background: #374151;
}

:deep(.dark .prose th), :deep(.dark .prose td) {
  border-color: #4b5563;
}
</style>
