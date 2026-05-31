<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="visible" class="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50" @click.self="$emit('close')">
        <div class="bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 rounded-2xl w-full max-w-2xl max-h-[85vh] overflow-hidden shadow-2xl shadow-black/20 dark:shadow-black/50">
          <!-- Header -->
          <div class="flex items-center justify-between px-6 py-4 border-b border-zinc-200 dark:border-zinc-800">
            <h2 class="text-lg font-semibold text-zinc-800 dark:text-zinc-100">文档入库向导</h2>
            <button @click="$emit('close')" class="p-1.5 text-zinc-400 dark:text-zinc-500 hover:text-zinc-600 dark:hover:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 rounded-lg transition-colors">
              <X class="w-5 h-5" />
            </button>
          </div>

          <!-- Steps indicator -->
          <div class="px-6 py-3 border-b border-zinc-200 dark:border-zinc-800 flex items-center gap-2">
            <div v-for="(s, i) in steps" :key="i" class="flex items-center gap-2">
              <div class="w-6 h-6 rounded-full flex items-center justify-center text-xs font-medium transition-colors"
                :class="i < step ? 'bg-emerald-500 text-white' : i === step ? 'bg-violet-600 text-white' : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-400 dark:text-zinc-500'">
                <Check v-if="i < step" class="w-3.5 h-3.5" />
                <span v-else>{{ i + 1 }}</span>
              </div>
              <span class="text-xs" :class="i === step ? 'text-violet-600 dark:text-violet-400 font-medium' : 'text-zinc-400 dark:text-zinc-500'">{{ s }}</span>
              <div v-if="i < steps.length - 1" class="w-8 h-px bg-zinc-200 dark:bg-zinc-800"></div>
            </div>
          </div>

          <!-- Body -->
          <div class="overflow-y-auto max-h-[calc(85vh-200px)] p-6">
            <!-- Step 1: 选择文档 -->
            <div v-if="step === 0">
              <!-- 笔记导入模式 -->
              <div v-if="noteToImport" class="border-2 border-dashed border-emerald-300 dark:border-emerald-700 rounded-xl p-6 bg-emerald-50/50 dark:bg-emerald-900/10">
                <div class="flex items-center gap-2 mb-3">
                  <FileText class="w-5 h-5 text-emerald-500" />
                  <span class="text-sm font-medium text-emerald-700 dark:text-emerald-400">从笔记导入</span>
                </div>
                <p class="text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1">{{ noteToImport.title }}</p>
                <p class="text-xs text-zinc-500 dark:text-zinc-400 line-clamp-3">{{ noteToImport.content }}</p>
                <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-2">
                  字符数: {{ noteToImport.content?.length || 0 }} | 
                  状态: <span v-if="noteToImport.is_imported" class="text-amber-500">已导入过</span><span v-else class="text-emerald-500">未导入</span>
                </p>
              </div>
              <!-- 普通文件上传模式 -->
              <div v-else
                @drop.prevent="handleDrop"
                @dragover.prevent="dragOver = true"
                @dragleave="dragOver = false"
                @click="$refs.wizardFileInput.click()"
                class="border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all"
                :class="dragOver
                  ? 'border-violet-400 bg-violet-50 dark:bg-violet-600/10'
                  : 'border-zinc-300 dark:border-zinc-700 hover:border-violet-300 dark:hover:border-violet-600/50 hover:bg-zinc-50 dark:hover:bg-zinc-900/50'"
              >
                <Upload class="w-10 h-10 mx-auto mb-3 text-zinc-400 dark:text-zinc-500" />
                <p class="text-sm font-medium text-zinc-700 dark:text-zinc-200">
                  {{ selectedFile ? selectedFile.name : '拖拽文件到此处或点击选择' }}
                </p>
                <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-1">支持 .md .txt .pdf .docx</p>
                <p v-if="selectedFile" class="text-xs text-emerald-500 dark:text-emerald-400 mt-2">
                  文件大小: {{ formatSize(selectedFile.size) }}
                </p>
              </div>
              <input type="file" ref="wizardFileInput" accept=".md,.txt,.pdf,.docx" class="hidden" @change="handleFileSelect" />
            </div>

            <!-- Step 2: 选择切块方法 -->
            <div v-if="step === 1">
              <p class="text-sm text-zinc-500 dark:text-zinc-400 mb-4">选择适合您文档的切块策略：</p>
              <div class="grid grid-cols-2 gap-3">
                <button v-for="s in strategies" :key="s.id"
                  @click="selectedStrategy = s.id"
                  class="p-4 rounded-xl border text-left transition-all"
                  :class="selectedStrategy === s.id
                    ? 'border-violet-600 bg-violet-50 dark:bg-violet-600/10'
                    : 'border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 dark:hover:border-zinc-700'"
                >
                  <div class="flex items-center gap-2 mb-2">
                    <component :is="strategyIcon(s.id)" class="w-4 h-4"
                      :class="selectedStrategy === s.id ? 'text-violet-600 dark:text-violet-400' : 'text-zinc-400 dark:text-zinc-500'" />
                    <span class="text-sm font-medium" :class="selectedStrategy === s.id ? 'text-violet-700 dark:text-violet-300' : 'text-zinc-700 dark:text-zinc-200'">{{ s.name }}</span>
                    <Check v-if="selectedStrategy === s.id" class="w-4 h-4 ml-auto text-violet-500" />
                  </div>
                  <p class="text-xs text-zinc-400 dark:text-zinc-500 leading-relaxed">{{ s.description }}</p>
                </button>
              </div>

              <!-- 参数调节 -->
              <div class="mt-4 p-4 bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl">
                <div class="flex items-center justify-between mb-3">
                  <p class="text-xs font-medium text-zinc-500 dark:text-zinc-400">切块参数</p>
                  <button @click="resetChunkDefaults" class="text-[10px] text-violet-500 hover:text-violet-400 transition-colors">恢复默认</button>
                </div>
                <div class="space-y-3">
                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label class="text-xs text-zinc-500 dark:text-zinc-400">子块大小</label>
                      <div class="flex items-center gap-1.5">
                        <input v-model.number="chunkSize" type="number" min="100" max="4000" step="50"
                          class="w-16 px-1.5 py-0.5 text-xs font-mono text-center bg-white dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-violet-600 dark:text-violet-400 focus:outline-none focus:border-violet-500" />
                        <span class="text-[10px] text-zinc-400">字</span>
                      </div>
                    </div>
                    <input v-model.number="chunkSize" type="range" min="100" max="4000" step="50"
                      class="w-full h-1.5 bg-zinc-200 dark:bg-zinc-800 rounded-full appearance-none cursor-pointer accent-violet-600" />
                  </div>
                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label class="text-xs text-zinc-500 dark:text-zinc-400">父块大小</label>
                      <div class="flex items-center gap-1.5">
                        <input v-model.number="parentChunkSize" type="number" min="200" max="8000" step="100"
                          class="w-16 px-1.5 py-0.5 text-xs font-mono text-center bg-white dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-violet-600 dark:text-violet-400 focus:outline-none focus:border-violet-500" />
                        <span class="text-[10px] text-zinc-400">字</span>
                      </div>
                    </div>
                    <input v-model.number="parentChunkSize" type="range" min="200" max="8000" step="100"
                      class="w-full h-1.5 bg-zinc-200 dark:bg-zinc-800 rounded-full appearance-none cursor-pointer accent-violet-600" />
                  </div>
                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label class="text-xs text-zinc-500 dark:text-zinc-400">重叠大小</label>
                      <div class="flex items-center gap-1.5">
                        <input v-model.number="chunkOverlap" type="number" min="0" max="1000" step="25"
                          class="w-16 px-1.5 py-0.5 text-xs font-mono text-center bg-white dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded text-violet-600 dark:text-violet-400 focus:outline-none focus:border-violet-500" />
                        <span class="text-[10px] text-zinc-400">字</span>
                      </div>
                    </div>
                    <input v-model.number="chunkOverlap" type="range" min="0" max="1000" step="25"
                      class="w-full h-1.5 bg-zinc-200 dark:bg-zinc-800 rounded-full appearance-none cursor-pointer accent-violet-600" />
                  </div>
                </div>
              </div>

              <!-- Embedding 模型选择（可折叠） -->
              <div class="mt-4 bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl">
                <button @click="showEmbedding = !showEmbedding" class="w-full flex items-center justify-between p-4 text-xs font-medium text-zinc-500 dark:text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-300 transition-colors">
                  <span class="flex items-center gap-2">
                    <Cpu class="w-3.5 h-3.5" />
                    Embedding 模型
                    <span class="text-[10px] text-zinc-400 dark:text-zinc-600">({{ selectedEmbedding || 'BGE-M3 本地' }})</span>
                  </span>
                  <ChevronDown class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-180': showEmbedding }" />
                </button>
                <div v-if="showEmbedding" class="px-4 pb-4 space-y-2">
                  <button
                    @click="selectedEmbedding = ''"
                    class="w-full flex items-center gap-3 p-3 rounded-lg border text-left transition-all"
                    :class="!selectedEmbedding
                      ? 'border-violet-600 bg-violet-50 dark:bg-violet-600/10'
                      : 'border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 dark:hover:border-zinc-700'"
                  >
                    <Cpu class="w-4 h-4 flex-shrink-0" :class="!selectedEmbedding ? 'text-violet-600 dark:text-violet-400' : 'text-zinc-400 dark:text-zinc-500'" />
                    <div class="flex-1 min-w-0">
                      <span class="text-sm font-medium" :class="!selectedEmbedding ? 'text-violet-700 dark:text-violet-300' : 'text-zinc-700 dark:text-zinc-200'">BGE-M3（本地）</span>
                      <p class="text-xs text-zinc-400 dark:text-zinc-500">本地模型，无需 API Key</p>
                    </div>
                    <Check v-if="!selectedEmbedding" class="w-4 h-4 text-violet-500 flex-shrink-0" />
                  </button>
                  <button
                    v-for="m in embeddingModels"
                    :key="m.id"
                    @click="selectedEmbedding = m.id"
                    class="w-full flex items-center gap-3 p-3 rounded-lg border text-left transition-all"
                    :class="selectedEmbedding === m.id
                      ? 'border-violet-600 bg-violet-50 dark:bg-violet-600/10'
                      : 'border-zinc-200 dark:border-zinc-800 hover:border-zinc-300 dark:hover:border-zinc-700'"
                  >
                    <Cloud class="w-4 h-4 flex-shrink-0" :class="selectedEmbedding === m.id ? 'text-violet-600 dark:text-violet-400' : 'text-zinc-400 dark:text-zinc-500'" />
                    <div class="flex-1 min-w-0">
                      <span class="text-sm font-medium" :class="selectedEmbedding === m.id ? 'text-violet-700 dark:text-violet-300' : 'text-zinc-700 dark:text-zinc-200'">{{ m.id }}</span>
                      <p v-if="m.provider" class="text-xs text-zinc-400 dark:text-zinc-500">{{ m.provider }}</p>
                    </div>
                    <Check v-if="selectedEmbedding === m.id" class="w-4 h-4 text-violet-500 flex-shrink-0" />
                  </button>
                </div>
              </div>

              <!-- VL 多模态模型选择（可折叠） -->
              <div class="mt-4 bg-amber-50 dark:bg-amber-600/10 border border-amber-200 dark:border-amber-800/50 rounded-xl">
                <button @click="showVlModels = !showVlModels" class="w-full flex items-center justify-between p-4 text-xs font-medium text-amber-700 dark:text-amber-400 hover:text-amber-800 dark:hover:text-amber-300 transition-colors">
                  <span class="flex items-center gap-2">
                    <Eye class="w-3.5 h-3.5" />
                    多模态图片分析（可选）
                    <span class="text-[10px] text-amber-500 dark:text-amber-600">({{ selectedVlModel || '未启用' }})</span>
                  </span>
                  <ChevronDown class="w-3.5 h-3.5 transition-transform" :class="{ 'rotate-180': showVlModels }" />
                </button>
                <div v-if="showVlModels" class="px-4 pb-4 space-y-2">
                  <p class="text-xs text-amber-500 dark:text-amber-500 mb-2">PDF 文档中的图片将被提取并用多模态模型分析</p>
                  <div v-if="vlModels.length > 0" class="space-y-2">
                    <button
                      @click="selectedVlModel = ''"
                      class="w-full flex items-center gap-3 p-3 rounded-lg border text-left transition-all"
                      :class="!selectedVlModel
                        ? 'border-amber-400 bg-amber-50 dark:bg-amber-600/20'
                        : 'border-zinc-200 dark:border-zinc-800 hover:border-amber-300'"
                    >
                      <Eye class="w-4 h-4 flex-shrink-0 text-zinc-400" />
                      <span class="text-sm text-zinc-600 dark:text-zinc-300">不启用图片分析</span>
                      <Check v-if="!selectedVlModel" class="w-4 h-4 ml-auto text-amber-500" />
                    </button>
                    <button
                      v-for="m in vlModels"
                      :key="m.id"
                      @click="selectedVlModel = m.id"
                      class="w-full flex items-center gap-3 p-3 rounded-lg border text-left transition-all"
                      :class="selectedVlModel === m.id
                        ? 'border-amber-400 bg-amber-50 dark:bg-amber-600/20'
                        : 'border-zinc-200 dark:border-zinc-800 hover:border-amber-300'"
                    >
                      <Eye class="w-4 h-4 flex-shrink-0" :class="selectedVlModel === m.id ? 'text-amber-600 dark:text-amber-400' : 'text-zinc-400'" />
                      <div class="flex-1 min-w-0">
                        <span class="text-sm font-medium" :class="selectedVlModel === m.id ? 'text-amber-700 dark:text-amber-300' : 'text-zinc-600 dark:text-zinc-300'">{{ m.id }}</span>
                        <p v-if="m.provider" class="text-xs text-zinc-400 dark:text-zinc-500">{{ m.provider }}</p>
                      </div>
                      <Check v-if="selectedVlModel === m.id" class="w-4 h-4 text-amber-500 flex-shrink-0" />
                    </button>
                  </div>
                  <div v-else class="text-center py-3">
                    <p class="text-xs text-amber-500 dark:text-amber-400">暂无可用的多模态模型</p>
                  </div>
                </div>
              </div>
            </div>

            <!-- Step 3: 预览切块结果 -->
            <div v-if="step === 2">
              <div v-if="previewLoading" class="flex flex-col items-center justify-center py-12">
                <Loader2 class="w-8 h-8 animate-spin text-violet-500 mb-3" />
                <p class="text-sm text-zinc-500 dark:text-zinc-400">正在分析文档并预览切块...</p>
              </div>
              <div v-else-if="previewData">
                <div class="flex items-center gap-4 mb-4 p-3 bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl">
                  <div class="text-center">
                    <p class="text-lg font-bold text-violet-600 dark:text-violet-400">{{ previewData.total_chunks }}</p>
                    <p class="text-xs text-zinc-400 dark:text-zinc-500">总块数</p>
                  </div>
                  <div class="w-px h-8 bg-zinc-200 dark:bg-zinc-800"></div>
                  <div class="text-center">
                    <p class="text-lg font-bold text-zinc-700 dark:text-zinc-200">{{ strategyName(previewData.chunk_strategy) }}</p>
                    <p class="text-xs text-zinc-400 dark:text-zinc-500">切块策略</p>
                  </div>
                  <div class="w-px h-8 bg-zinc-200 dark:bg-zinc-800"></div>
                  <div class="text-center">
                    <p class="text-lg font-bold text-zinc-700 dark:text-zinc-200">{{ previewData.file_name }}</p>
                    <p class="text-xs text-zinc-400 dark:text-zinc-500">文件名</p>
                  </div>
                </div>

                <p class="text-xs text-zinc-400 dark:text-zinc-500 mb-3">切块预览（连贯展示，带块标记）：</p>
                <div class="bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-lg p-4 max-h-96 overflow-y-auto">
                    <div class="text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed whitespace-pre-wrap">
                        <template v-for="chunk in previewData.preview.slice(0, 50)" :key="chunk.index">
                            <span class="inline-flex items-center gap-1 bg-violet-100 dark:bg-violet-900/50 text-violet-700 dark:text-violet-300 px-2 py-0.5 rounded text-xs font-mono mr-2 mb-1">
                                #{{ chunk.index }} ({{ chunk.length }}字)
                            </span>
                            {{ chunk.text }}
                        </template>
                    </div>
                </div>
              </div>
              <div v-else class="text-center py-12 text-zinc-400 dark:text-zinc-500">
                <p class="text-sm">预览数据加载失败</p>
              </div>
            </div>

            <!-- Step 4: 确认入库 -->
            <div v-if="step === 3">
              <div v-if="ingesting" class="flex flex-col items-center justify-center py-12">
                <Loader2 class="w-8 h-8 animate-spin text-violet-500 mb-3" />
                <p class="text-sm text-zinc-500 dark:text-zinc-400">正在向量化并入库...</p>
                <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-1">这可能需要几秒到几分钟</p>
              </div>
              <div v-else-if="ingestResult">
                <div class="text-center py-8">
                  <div class="w-16 h-16 mx-auto mb-4 rounded-full flex items-center justify-center"
                    :class="ingestResult.status === 'completed' ? 'bg-emerald-100 dark:bg-emerald-600/20' : 'bg-red-100 dark:bg-red-600/20'">
                    <Check v-if="ingestResult.status === 'completed'" class="w-8 h-8 text-emerald-500" />
                    <X v-else class="w-8 h-8 text-red-500" />
                  </div>
                  <p class="text-lg font-medium text-zinc-800 dark:text-zinc-100">
                    {{ ingestResult.status === 'completed' ? '入库成功！' : '入库失败' }}
                  </p>
                  <p v-if="ingestResult.status === 'completed'" class="text-sm text-zinc-500 dark:text-zinc-400 mt-2">
                    已生成 {{ ingestResult.chunk_count }} 个向量块
                  </p>
                  <p v-if="ingestResult.error" class="text-sm text-red-400 dark:text-red-400 mt-2">
                    {{ ingestResult.error }}
                  </p>
                </div>
              </div>
              <div v-else>
                <div class="p-4 bg-zinc-50 dark:bg-zinc-900/50 border border-zinc-200 dark:border-zinc-800 rounded-xl space-y-3">
                  <div class="flex items-center justify-between">
                    <span class="text-sm text-zinc-500 dark:text-zinc-400">文件名</span>
                    <span class="text-sm font-medium text-zinc-700 dark:text-zinc-200">{{ selectedFile?.name }}</span>
                  </div>
                  <div class="flex items-center justify-between">
                    <span class="text-sm text-zinc-500 dark:text-zinc-400">切块策略</span>
                    <span class="text-sm font-medium text-zinc-700 dark:text-zinc-200">{{ strategyName(selectedStrategy) }}</span>
                  </div>
                  <div class="flex items-center justify-between">
                    <span class="text-sm text-zinc-500 dark:text-zinc-400">切块数量</span>
                    <span class="text-sm font-medium text-violet-600 dark:text-violet-400">{{ previewData?.total_chunks || 0 }}</span>
                  </div>
                  <div class="flex items-center justify-between">
                    <span class="text-sm text-zinc-500 dark:text-zinc-400">Embedding</span>
                    <span class="text-sm font-medium text-zinc-700 dark:text-zinc-200">{{ selectedEmbedding || '未选择' }}</span>
                  </div>
                  <div class="flex items-center justify-between">
                    <span class="text-sm text-zinc-500 dark:text-zinc-400">参数</span>
                    <span class="text-xs font-mono text-zinc-500 dark:text-zinc-400">size={{ chunkSize }}, parent={{ parentChunkSize }}, overlap={{ chunkOverlap }}</span>
                  </div>
                </div>
                <p class="text-xs text-zinc-400 dark:text-zinc-500 mt-3 text-center">确认后将对文档进行向量化并存储到知识库</p>
              </div>
            </div>
          </div>

          <!-- Footer -->
          <div class="px-6 py-4 border-t border-zinc-200 dark:border-zinc-800 flex items-center justify-between">
            <button v-if="step > 0 && !ingesting && !ingestResult"
              @click="step--"
              class="px-4 py-2 text-sm font-medium text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 rounded-lg transition-colors">
              上一步
            </button>
            <div v-else></div>
            <div class="flex items-center gap-2">
              <button v-if="step < 3 && !ingesting && !ingestResult"
                @click="handleNext"
                :disabled="!canProceed"
                class="px-4 py-2 text-sm font-medium rounded-lg transition-colors"
                :class="canProceed ? 'bg-violet-600 text-white hover:bg-violet-700' : 'bg-zinc-200 dark:bg-zinc-800 text-zinc-400 cursor-not-allowed'">
                {{ step === 2 ? '开始入库' : '下一步' }}
              </button>
              <button v-if="ingestResult?.status === 'failed'"
                @click="retryIngest"
                class="px-4 py-2 text-sm font-medium bg-violet-600 text-white hover:bg-violet-700 rounded-lg transition-colors">
                重试
              </button>
              <button v-if="ingestResult?.status === 'completed'"
                @click="$emit('close')"
                class="px-4 py-2 text-sm font-medium bg-violet-600 text-white hover:bg-violet-700 rounded-lg transition-colors">
                完成
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { X, Check, Upload, Loader2, FileText, Hash, BookOpen, Table2, Brain, Cloud, Eye, ChevronDown } from 'lucide-vue-next'
import { getChunkStrategies, previewChunks, confirmIngest, getAvailableModels, getKbConfig } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  noteToImport: { type: Object, default: null }
})

const emit = defineEmits(['close'])

const steps = ['选择文档', '切块方法', '预览结果', '确认入库']
const step = ref(0)
const dragOver = ref(false)
const selectedFile = ref(null)
const selectedStrategy = ref('naive')
const strategies = ref([])
const CHUNK_DEFAULTS = { size: 512, parent: 2048, overlap: 150 }
const chunkSize = ref(CHUNK_DEFAULTS.size)
const parentChunkSize = ref(CHUNK_DEFAULTS.parent)
const chunkOverlap = ref(CHUNK_DEFAULTS.overlap)
const embeddingModels = ref([])
const selectedEmbedding = ref('')
const vlModels = ref([])
const selectedVlModel = ref('')

// 当弹窗打开时，加载默认embedding模型
watch(() => props.visible, async (val) => {
  if (val) {
    // 每次打开都重新加载模型列表和默认选择，确保是最新的
    selectedEmbedding.value = ''
    
    // 先尝试从后端 KB 配置读取
    try {
      const kbConfigRes = await getKbConfig()
      if (kbConfigRes.config && kbConfigRes.config.embedding_model) {
        selectedEmbedding.value = kbConfigRes.config.embedding_model
      }
    } catch (e) {
      console.warn('读取 KB 配置失败:', e)
    }

    // 如果后端没有，则从 localStorage 读取
    if (!selectedEmbedding.value) {
      const savedModel = localStorage.getItem('nianain_retrieval_model')
      if (savedModel) {
        selectedEmbedding.value = savedModel
      }
    }

    // 加载模型列表
    try {
      const res = await getAvailableModels('embedding')
      const grouped = res.models || res || {}
      const flat = []
      if (typeof grouped === 'object' && !Array.isArray(grouped)) {
        for (const [provider, models] of Object.entries(grouped)) {
          for (const id of models) {
            flat.push({ id, provider })
          }
        }
      }
      embeddingModels.value = flat
      
      // 确保选择的模型在列表中，否则清空选择
      if (selectedEmbedding.value && !flat.some(m => m.id === selectedEmbedding.value)) {
        selectedEmbedding.value = ''
      }
    } catch {
      embeddingModels.value = []
    }
  }
})

const previewLoading = ref(false)
const previewData = ref(null)
const ingesting = ref(false)
const ingestResult = ref(null)
const showEmbedding = ref(false)
const showVlModels = ref(false)


const canProceed = computed(() => {
  if (step.value === 0) return !!selectedFile.value
  if (step.value === 1) return !!selectedStrategy.value  // embedding 可选，为空时用本地 BGE-M3
  if (step.value === 2) return !!previewData.value
  return false
})

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function resetChunkDefaults() {
  chunkSize.value = CHUNK_DEFAULTS.size
  parentChunkSize.value = CHUNK_DEFAULTS.parent
  chunkOverlap.value = CHUNK_DEFAULTS.overlap
}

function strategyIcon(id) {
  const icons = { naive: FileText, markdown: Hash, qa: BookOpen, paper: Brain, table: Table2, semantic: Brain }
  return icons[id] || FileText
}

function strategyName(id) {
  const names = { naive: '通用切块', markdown: 'Markdown 感知', qa: '问答对', paper: '论文模式', table: '表格模式', semantic: '语义切块' }
  return names[id] || id
}

function handleDrop(e) {
  dragOver.value = false
  const file = e.dataTransfer.files[0]
  if (file) selectedFile.value = file
}

function handleFileSelect(e) {
  const file = e.target.files[0]
  if (file) selectedFile.value = file
}

async function handleNext() {
  if (step.value === 0) {
    step.value = 1
    if (strategies.value.length === 0) {
      try {
        const res = await getChunkStrategies()
        strategies.value = res.strategies || []
      } catch {
        strategies.value = [
          { id: 'naive', name: '通用切块', description: '适用于大多数文档' },
          { id: 'markdown', name: 'Markdown 感知', description: '按标题层级切分' },
          { id: 'qa', name: '问答对', description: '检测 Q&A 格式' },
          { id: 'paper', name: '论文模式', description: '识别论文章节结构' },
          { id: 'table', name: '表格模式', description: '按表格行切分' },
        ]
      }
    }
    if (vlModels.value.length === 0) {
      try {
        const res = await getAvailableModels('vl')
        const grouped = res.models || res || {}
        const flat = []
        if (typeof grouped === 'object' && !Array.isArray(grouped)) {
          for (const [provider, models] of Object.entries(grouped)) {
            for (const id of models) {
              flat.push({ id, provider })
            }
          }
        }
        vlModels.value = flat
      } catch {
        vlModels.value = []
      }
    }
  } else if (step.value === 1) {
    step.value = 2
    await loadPreview()
  } else if (step.value === 2) {
    step.value = 3
    await handleIngest()
  }
}

async function loadPreview() {
  previewLoading.value = true
  previewData.value = null
  try {
    const res = await previewChunks(selectedFile.value, selectedStrategy.value, {
      chunk_size: chunkSize.value,
      parent_chunk_size: parentChunkSize.value,
      chunk_overlap: chunkOverlap.value
    })
    previewData.value = res
  } catch (e) {
    console.error('预览失败:', e)
  } finally {
    previewLoading.value = false
  }
}

async function handleIngest() {
  if (!previewData.value) return
  ingesting.value = true
  ingestResult.value = null
  try {
    const res = await confirmIngest({
      temp_file: previewData.value.temp_file,
      file_name: previewData.value.file_name,
      chunk_strategy: selectedStrategy.value,
      chunk_size: chunkSize.value,
      parent_chunk_size: parentChunkSize.value,
      chunk_overlap: chunkOverlap.value,
      embedding_model: selectedEmbedding.value || null,
      vl_model: selectedVlModel.value || null
    })
    ingestResult.value = res
    if (res.status === 'completed') {
      window.dispatchEvent(new Event('kb-documents-changed'))
      // 上传完成后，延迟重置，让用户看到成功状态，然后可以重新上传
      setTimeout(() => {
        resetWizard()
      }, 2000)
    }
  } catch (e) {
    ingestResult.value = { status: 'failed', error: e.message }
  } finally {
    ingesting.value = false
  }
}

function resetWizard() {
  step.value = 0
  selectedFile.value = null
  selectedStrategy.value = 'naive'
  previewData.value = null
  ingestResult.value = null
  previewLoading.value = false
  ingesting.value = false
  resetChunkDefaults()
}

async function retryIngest() {
  ingestResult.value = null
  await handleIngest()
}
</script>

<style scoped>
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
