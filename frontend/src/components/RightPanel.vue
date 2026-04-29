<template>
  <Transition name="panel-slide">
    <aside v-if="visible" class="relative w-[380px] h-full bg-white dark:bg-zinc-950 border-l border-zinc-200 dark:border-zinc-800 flex flex-col flex-shrink-0">
  <!-- 收起按钮 -->
  <button @click="$emit('close')" class="absolute -left-3 top-4 w-6 h-6 bg-white dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-full flex items-center justify-center shadow-sm hover:shadow-md hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-all z-10 group" title="收起侧边栏">
    <ChevronRight class="w-3.5 h-3.5 text-zinc-500 group-hover:text-zinc-700 dark:group-hover:text-zinc-300 transition-colors" />
  </button>

      <!-- Tab切换 -->
      <div class="flex border-b border-zinc-200 dark:border-zinc-800">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          @click="$emit('update:tab', tab.key)"
          class="flex-1 flex items-center justify-center gap-2 px-4 py-3 text-sm font-medium transition-all border-b-2"
          :class="activeTab === tab.key
            ? 'text-violet-600 dark:text-violet-400 border-violet-500 bg-violet-50 dark:bg-violet-600/5'
            : 'text-zinc-500 border-transparent hover:text-zinc-700 dark:hover:text-zinc-300'"
        >
          <component :is="tab.icon" class="w-4 h-4" />
          {{ tab.label }}
        </button>
      </div>

      <!-- ====== 知识库 Tab ====== -->
      <div v-if="activeTab === 'knowledge'" class="flex-1 flex flex-col overflow-hidden">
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
                  <p class="text-xs text-zinc-400 dark:text-zinc-600">{{ formatDocSize(doc.size) }} · {{ formatDocTime(doc.created_at) }}</p>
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
      </div>

      <!-- ====== 设置 Tab ====== -->
      <div v-if="activeTab === 'settings'" class="flex-1 overflow-y-auto">
        <!-- 外观 -->
        <div class="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800">
          <h3 class="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">外观</h3>
          <div class="grid grid-cols-3 gap-2">
            <button
              v-for="opt in themeOptions"
              :key="opt.value"
              @click="$emit('update:theme', opt.value)"
              class="flex flex-col items-center gap-1.5 p-3 rounded-xl border text-sm transition-all"
              :class="theme === opt.value
                ? 'border-violet-600 bg-violet-50 dark:bg-violet-600/10 text-violet-700 dark:text-violet-300'
                : 'border-zinc-300 dark:border-zinc-800 bg-zinc-100 dark:bg-zinc-900 text-zinc-600 dark:text-zinc-400 hover:border-zinc-400 dark:hover:border-zinc-700'"
            >
              <component :is="opt.icon" class="w-5 h-5" />
              <span>{{ opt.label }}</span>
            </button>
          </div>
        </div>

        <!-- 默认模型（可折叠） -->
        <div class="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800">
          <button @click="showDefaultModel = !showDefaultModel" class="w-full flex items-center justify-between text-xs font-medium text-zinc-500 uppercase tracking-wider hover:text-zinc-300 transition-colors">
    <span>默认模型</span>
    <ChevronRight class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-90': showDefaultModel }" />
  </button>
  <div v-if="showDefaultModel" class="mt-4">
          <div v-if="modelLoading" class="text-sm text-zinc-500">加载模型列表...</div>
          <div v-else class="space-y-3 max-h-64 overflow-y-auto">
            <div v-for="(models, provider) in availableModels" :key="provider">
              <button @click="expandedProviders[provider] = !expandedProviders[provider]" class="w-full flex items-center justify-between text-xs text-zinc-400 dark:text-zinc-600 mb-1.5 px-1 hover:text-zinc-300">
          <span>{{ provider }}</span>
          <ChevronRight class="w-3 h-3 transition-transform" :class="{ 'rotate-90': expandedProviders[provider] }" />
        </button>
        <div v-if="expandedProviders[provider]" class="ml-2">
              <button
                v-for="m in models"
                :key="m"
                @click="$emit('update:defaultModel', m)"
                class="w-full text-left px-3 py-2 rounded-lg text-sm transition-all mb-0.5"
                :class="defaultModel === m
                  ? 'bg-violet-50 dark:bg-violet-600/20 text-violet-700 dark:text-violet-300 border border-violet-300 dark:border-violet-600/30'
                  : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-900 hover:text-zinc-800 dark:hover:text-zinc-200'"
              >
                <div class="flex items-center justify-between">
                  <span>{{ formatModelName(m) }}</span>
                  <Check v-if="defaultModel === m" class="w-4 h-4 text-violet-400" />
                </div>
              </button>
            </div>
          </div>
        </div>
</div>
</div>

        <!-- 高级设置（可折叠） -->
        <div class="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800">
          <button @click="showAdvanced = !showAdvanced" class="w-full flex items-center justify-between text-xs font-medium text-zinc-500 uppercase tracking-wider hover:text-zinc-300 transition-colors">
            <span>高级设置</span>
            <ChevronRight class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-90': showAdvanced }" />
          </button>
          <div v-if="showAdvanced" class="mt-4 space-y-4">
            <!-- 检索参数 -->
            <div>
              <h4 class="text-xs text-zinc-500 mb-2">检索参数</h4>
              <div class="grid grid-cols-2 gap-2">
                <div>
                  <label class="text-[10px] text-zinc-500">Top-K 召回数</label>
                  <input v-model.number="cfgRetrieval.top_k" type="number" min="1" max="20" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
                <div>
                  <label class="text-[10px] text-zinc-500">Rerank Top-K</label>
                  <input v-model.number="cfgRetrieval.rerank_top_k" type="number" min="1" max="10" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
                <div>
                  <label class="text-[10px] text-zinc-500">BM25 阈值</label>
                  <input v-model.number="cfgRetrieval.sparse_threshold" type="number" min="0.5" max="1" step="0.01" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
                <div>
                  <label class="text-[10px] text-zinc-500">稀疏权重</label>
                  <input v-model.number="cfgRetrieval.sparse_weight" type="number" min="0" max="1" step="0.05" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
              </div>
            </div>
            <!-- 模型参数 -->
            <div>
              <h4 class="text-xs text-zinc-500 mb-2">模型参数</h4>
              <div class="grid grid-cols-2 gap-2">
                <div>
                  <label class="text-[10px] text-zinc-500">Temperature</label>
                  <input v-model.number="cfgModel.temperature" type="number" min="0" max="2" step="0.05" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
                <div>
                  <label class="text-[10px] text-zinc-500">Max Tokens</label>
                  <input v-model.number="cfgModel.max_tokens" type="number" min="512" max="16384" step="512" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
              </div>
            </div>
            <!-- 缓存策略 -->
            <div>
              <h4 class="text-xs text-zinc-500 mb-2">缓存策略</h4>
              <div class="grid grid-cols-2 gap-2">
                <div>
                  <label class="text-[10px] text-zinc-500">Redis TTL (秒)</label>
                  <input v-model.number="cfgCache.redis_ttl" type="number" min="60" max="86400" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
                <div>
                  <label class="text-[10px] text-zinc-500">FAQ 自动添加(次)</label>
                  <input v-model.number="cfgFaq.auto_add_threshold" type="number" min="1" max="20" class="w-full px-2 py-1 text-xs bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-zinc-700 dark:text-zinc-300" />
                </div>
              </div>
            </div>
            <!-- 一键恢复默认 -->
            <button @click="handleResetSettings" class="w-full py-2 text-xs font-medium text-red-500 border border-red-500/30 rounded-lg hover:bg-red-500/10 transition-colors">
              一键恢复默认配置
            </button>
          </div>
        </div>

        <!-- 关于 -->
        <div class="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800">
          <h3 class="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">关于</h3>
          <div class="flex justify-between text-sm">
            <span class="text-zinc-500">版本</span>
            <span class="text-zinc-700 dark:text-zinc-300">v2.0.0</span>
          </div>
        </div>

        <!-- 登出 -->
        <div class="px-5 py-4">
          <button
            @click="handleLogoutClick"
            class="w-full flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-medium rounded-xl transition-all"
            :class="logoutConfirm
              ? 'bg-red-600 text-white hover:bg-red-500'
              : 'bg-red-500/10 text-red-400 hover:bg-red-500/20 border border-red-500/20'"
          >
            <LogOut class="w-4 h-4" />
            {{ logoutConfirm ? '确认退出？' : '退出登录' }}
          </button>
        </div>
      </div>
    </aside>
  </Transition>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from 'vue'
import { X, Upload, FileText, Trash2, ChevronRight, Check, LogOut, Sun, Moon, Monitor, Database, Settings, Loader2, CheckCircle, XCircle } from 'lucide-vue-next'
import { getAvailableModels, listDocuments, getDocumentChunks, deleteDocument, uploadDocument, getSettings, resetSettings } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  activeTab: { type: String, default: 'knowledge' },  // 'knowledge' | 'settings'
  theme: { type: String, default: 'dark' },
  defaultModel: { type: String, default: 'qwen-max' },
  user: { type: Object, default: null }
})

const emit = defineEmits(['close', 'update:tab', 'update:theme', 'update:defaultModel', 'logout', 'upload-doc', 'delete-doc'])

const tabs = [
  { key: 'knowledge', label: '知识库', icon: Database },
  { key: 'settings', label: '设置', icon: Settings }
]

const themeOptions = [
  { value: 'dark', label: '深色', icon: Moon },
  { value: 'light', label: '浅色', icon: Sun },
  { value: 'system', label: '跟随系统', icon: Monitor }
]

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
    await uploadDocument(file)
    uploadSuccess.value = true
    setTimeout(() => { uploadSuccess.value = false; uploadingFile.value = null }, 4000)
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

// 默认模型
const showDefaultModel = ref(false)
const expandedProviders = reactive({})
// 高级设置
const showAdvanced = ref(false)
const cfgRetrieval = reactive({ top_k: 5, rerank_top_k: 3, sparse_threshold: 0.92, sparse_weight: 0.3, dense_weight: 0.7 })
const cfgModel = reactive({ default_model: 'qwen-max', temperature: 0.7, max_tokens: 8192 })
const cfgCache = reactive({ redis_ttl: 3600 })
const cfgFaq = reactive({ auto_add_threshold: 3, auto_add_window: 86400 })

async function loadSettings() {
  try {
    const s = await getSettings()
    Object.assign(cfgRetrieval, s.retrieval)
    Object.assign(cfgModel, s.model)
    Object.assign(cfgCache, s.cache)
    Object.assign(cfgFaq, s.faq)
  } catch {}
}

async function handleResetSettings() {
  if (!confirm('确认恢复所有检索/模型/缓存配置为默认值？')) return
  try {
    const s = await resetSettings()
    if (s.settings) {
      Object.assign(cfgRetrieval, s.settings.retrieval)
      Object.assign(cfgModel, s.settings.model)
      Object.assign(cfgCache, s.settings.cache)
      Object.assign(cfgFaq, s.settings.faq)
    }
  } catch {}
}

// 模型列表
const availableModels = ref({})
const modelLoading = ref(true)

async function loadModels() {
  modelLoading.value = true
  try {
    const res = await getAvailableModels()
    availableModels.value = res.models || {}
  } catch {
    availableModels.value = {
      '阿里云百炼': ['qwen-max', 'qwen3.5-flash', 'qwen3.5-plus', 'qwen-turbo'],
      'DeepSeek': ['deepseek-chat', 'deepseek-reasoner'],
      'NVIDIA NIM': ['deepseek-ai/deepseek-v4-flash', 'deepseek-ai/deepseek-v4-pro', 'moonshotai/kimi-k2-thinking', 'kimi-k2.5', 'z-ai/glm-5.1']
    }
  } finally {
    modelLoading.value = false
  }
}

function formatModelName(model) {
  const m = {
    'qwen-max': 'Qwen-Max', 'qwen3-max': 'Qwen3-Max',
    'qwen3.5-flash': 'Qwen3.5-Flash', 'qwen3.5-plus': 'Qwen3.5-Plus',
    'qwen-turbo': 'Qwen-Turbo', 'qwen-plus': 'Qwen-Plus', 'qwen-long': 'Qwen-Long',
    'deepseek-chat': 'DeepSeek-Chat', 'deepseek-reasoner': 'DeepSeek-Reasoner',
    'deepseek-v4-flash': 'DeepSeek-V4-Flash', 'deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'deepseek-v3.2': 'DeepSeek-V3.2',
    'deepseek-ai/deepseek-v4-flash': 'DeepSeek-V4-Flash',
    'deepseek-ai/deepseek-v4-pro': 'DeepSeek-V4-Pro',
    'moonshotai/kimi-k2-thinking': 'Kimi-K2-Thinking', 'kimi-k2.5': 'Kimi-K2.5',
    'minimax-2.7': 'MiniMax-2.7', 'z-ai/glm-5.1': 'GLM-5.1',
    'qwen3.5-122b-a10b': 'Qwen3.5-122B',
    'nvidia/llama-3.1-nemotron-70b-instruct': 'Llama-3.1-Nemotron'
  }
  return m[model] || model
}

// 登出
const logoutConfirm = ref(false)
function handleLogoutClick() {
  if (logoutConfirm.value) {
    emit('logout')
    logoutConfirm.value = false
  } else {
    logoutConfirm.value = true
    setTimeout(() => { logoutConfirm.value = false }, 3000)
  }
}

watch(() => props.visible, (val) => {
  if (val) {
    loadDocs()
    if (props.activeTab === 'settings') { loadModels(); loadSettings() }
  } else {
    logoutConfirm.value = false
  }
})

onMounted(() => {
  loadModels()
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
