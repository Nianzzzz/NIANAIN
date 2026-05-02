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
        <label
          class="flex flex-col items-center justify-center gap-2 p-6 border-2 border-dashed border-zinc-300 dark:border-zinc-700 rounded-xl cursor-pointer hover:border-violet-600/50 hover:bg-violet-50 dark:hover:bg-violet-600/5 transition-all"
          @dragover.prevent
          @drop.prevent="handleDrop"
        >
          <Upload class="w-8 h-8 text-zinc-400 dark:text-zinc-500" />
          <span class="text-sm text-zinc-500 dark:text-zinc-400">拖拽文件到此处或点击上传</span>
          <span class="text-xs text-zinc-400 dark:text-zinc-600">支持 .md .txt .pdf 文件</span>
          <input type="file" accept=".md,.txt,.pdf" class="hidden" @change="handleFileChange" ref="fileInput" />
        </label>
        <p v-if="uploadingFile" class="text-xs mt-2 flex items-center gap-1.5">
          <Loader2 v-if="!uploadSuccess && !uploadError" class="w-3 h-3 animate-spin text-zinc-400" />
          <CheckCircle v-else-if="uploadSuccess" class="w-3.5 h-3.5 text-emerald-500" />
          <XCircle v-else-if="uploadError" class="w-3.5 h-3.5 text-red-500" />
          <span :class="uploadSuccess ? 'text-emerald-500' : uploadError ? 'text-red-400' : 'text-zinc-400'">
            {{ uploadSuccess ? `${uploadingFile} 已成功导入知识库` : uploadError ? `${uploadingFile} 导入失败` : `正在导入 ${uploadingFile}...` }}
          </span>
        </p>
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
            <!-- 文档行 -->
            <div
              class="flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-900 transition-all cursor-pointer"
              :class="{ 'bg-zinc-100 dark:bg-zinc-900': expandedDoc === doc.id }"
              @click="toggleDocExpand(doc)"
            >
              <FileText class="w-4 h-4 text-zinc-500 flex-shrink-0" />
              <div class="flex-1 min-w-0">
                <p class="text-sm text-zinc-700 dark:text-zinc-300 truncate">{{ doc.title || doc.name || doc.filename }}</p>
                <p class="text-xs text-zinc-400 dark:text-zinc-600">
                  {{ formatDocSize(doc.file_size || doc.size) }} · {{ formatDocTime(doc.created_at) }}
                  <span v-if="doc.status === 'failed'" class="text-red-400 ml-1" :title="doc.error_message">· 导入失败</span>
                  <span v-else-if="doc.status === 'completed'" class="text-emerald-500 ml-1">· {{ doc.chunk_count || 0 }} 块</span>
                  <span v-else-if="doc.status === 'pending'" class="text-amber-400 ml-1">· 处理中</span>
                </p>
              </div>
              <ChevronRight class="w-4 h-4 text-zinc-600 transition-transform" :class="{ 'rotate-90': expandedDoc === doc.id }" />
              <button
                @click.stop="handleDeleteDoc(doc)"
                class="p-1 text-zinc-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all"
              >
                <Trash2 class="w-3.5 h-3.5" />
              </button>
            </div>

            <!-- 父子块详情 -->
            <div v-if="expandedDoc === doc.id" class="ml-4 mb-2 border-l-2 border-violet-400 dark:border-violet-600 pl-4 space-y-4 max-h-[28rem] overflow-y-auto">
              <div v-if="chunksLoading" class="text-xs text-zinc-500 py-2">加载中...</div>
              <div v-else-if="currentChunksData?.error" class="text-xs text-red-400 py-2">查询失败: {{ currentChunksData.error }}</div>
              <div v-else-if="!currentChunksData || currentChunksData.total_parents === 0" class="text-xs text-zinc-500 py-2">暂无切块数据</div>
              <div v-else>
                <div class="text-xs text-zinc-400 mb-2">
                  {{ currentChunksData.total_parents }} 个父块 · {{ currentChunksData.total_children }} 个子块
                </div>
                <div
                  v-for="block in currentChunksData.parent_blocks"
                  :key="block.parent_id"
                  class="mb-3"
                >
                  <!-- 父块标题 -->
                  <div class="flex items-center gap-2 mb-1.5">
                    <span class="px-1.5 py-0.5 text-[10px] font-semibold bg-violet-100 dark:bg-violet-900/30 text-violet-700 dark:text-violet-300 rounded">父块 {{ block.parent_id }}</span>
                    <span class="text-[10px] text-zinc-400">{{ block.parent_text.length }} 字符</span>
                    <span class="text-[10px] text-zinc-500">{{ block.children.length }} 个子块</span>
                  </div>
                  <!-- 父块完整内容 -->
                  <details class="mb-2">
                    <summary class="text-xs text-zinc-500 cursor-pointer hover:text-zinc-400 mb-1">查看父块完整内容</summary>
                    <div class="bg-zinc-100 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-3 text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed whitespace-pre-wrap max-h-32 overflow-y-auto">
                      {{ block.parent_text }}
                    </div>
                  </details>
                  <!-- 子块列表 -->
                  <div class="space-y-1">
                    <div
                      v-for="(child, cidx) in block.children"
                      :key="cidx"
                      class="bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-100 dark:border-zinc-800 rounded-lg px-3 py-2 text-xs"
                    >
                      <div class="flex items-center justify-between mb-0.5">
                        <span class="text-zinc-500">子块 {{ cidx + 1 }}</span>
                        <span class="text-zinc-400">{{ child.length }} 字符</span>
                      </div>
                      <p class="text-zinc-600 dark:text-zinc-400 leading-relaxed whitespace-pre-wrap">{{ child.text }}</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </aside>
  </Transition>
</template>

<script setup>
import { ref, watch } from 'vue'
import { Upload, FileText, Trash2, ChevronRight, Database, Loader2, CheckCircle, XCircle } from 'lucide-vue-next'
import { listDocuments, getDocumentChunks, deleteDocument, uploadDocument } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  user: { type: Object, default: null }
})

const emit = defineEmits(['close', 'upload-doc', 'delete-doc'])

// 文件上传
const fileInput = ref(null)
const uploadingFile = ref(null)
const uploadSuccess = ref(false)
const uploadError = ref(false)

async function doUpload(file) {
  uploadingFile.value = file.name
  uploadSuccess.value = false
  uploadError.value = false
  try {
    const result = await uploadDocument(file)
    if (result.status === 'failed') {
      uploadError.value = true
      console.error('Upload processing failed:', result.error_message)
      setTimeout(() => { uploadError.value = false; uploadingFile.value = null }, 6000)
    } else {
      uploadSuccess.value = true
      setTimeout(() => { uploadSuccess.value = false; uploadingFile.value = null }, 4000)
    }
    await loadDocs()
  } catch (e) {
    uploadError.value = true
    console.error('Upload failed:', e)
    setTimeout(() => { uploadError.value = false; uploadingFile.value = null }, 4000)
  }
}

function handleFileChange(e) {
  const file = e.target.files[0]
  if (file) doUpload(file)
}

function handleDrop(e) {
  const file = e.dataTransfer.files[0]
  if (file) doUpload(file)
}

// 文档列表
const docs = ref([])
const expandedDoc = ref(null)
const currentChunksData = ref(null)
const chunksLoading = ref(false)

async function loadDocs() {
  try {
    const result = await listDocuments()
    docs.value = result.documents || result || []
  } catch {
    docs.value = []
  }
}

async function toggleDocExpand(doc) {
  if (expandedDoc.value === doc.id) {
    expandedDoc.value = null
    currentChunksData.value = null
  } else {
    expandedDoc.value = doc.id
    chunksLoading.value = true
    try {
      const result = await getDocumentChunks(doc.id)
      currentChunksData.value = result.chunks || { parent_blocks: [], total_parents: 0, total_children: 0 }
    } catch {
      currentChunksData.value = { parent_blocks: [], total_parents: 0, total_children: 0, error: '加载失败' }
    } finally {
      chunksLoading.value = false
    }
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
  if (val) loadDocs()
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
.line-clamp-6 {
  display: -webkit-box;
  -webkit-line-clamp: 6;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
