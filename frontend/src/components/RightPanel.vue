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
                <div v-else class="space-y-3">
                  <div v-for="chunk in chunkViewerData.items" :key="chunk.index"
                    class="p-4 bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl">
                    <div class="flex items-center justify-between mb-2">
                      <span class="text-xs font-mono text-violet-500 dark:text-violet-400">#{{ chunk.index + 1 }}</span>
                      <span class="text-xs text-zinc-400 dark:text-zinc-500">{{ chunk.length }} 字符</span>
                    </div>
                    <p class="text-sm text-zinc-700 dark:text-zinc-300 leading-relaxed whitespace-pre-wrap">{{ chunk.text }}</p>
                  </div>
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
import { listDocuments, getDocumentChunks, deleteDocument, getAvailableModels } from '../api'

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

// 检索模型
const showRetrievalModel = ref(false)
const retrievalModels = ref([])
const currentRetrievalModel = ref(localStorage.getItem('nianain_retrieval_model') || '')

async function loadDocs() {
  try {
    const result = await listDocuments()
    docs.value = result.documents || result || []
  } catch {
    docs.value = []
  }
}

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
    if (!currentRetrievalModel.value && flat.length > 0) {
      currentRetrievalModel.value = flat[0].id
      localStorage.setItem('nianain_retrieval_model', flat[0].id)
    }
  } catch {
    retrievalModels.value = []
  }
}

function setRetrievalModel(modelId) {
  currentRetrievalModel.value = modelId
  localStorage.setItem('nianain_retrieval_model', modelId)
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
</style>
