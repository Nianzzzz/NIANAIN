<template>
  <div class="relative" v-click-outside="closeDropdown">
    <!-- 触发按钮 -->
    <button
      @click="isOpen = !isOpen"
      class="flex items-center gap-1.5 bg-white dark:bg-zinc-700 hover:bg-zinc-100 dark:hover:bg-zinc-600 border border-zinc-300 dark:border-zinc-500 rounded-lg text-sm text-zinc-800 dark:text-zinc-200 transition-all shadow-sm"
      :class="compact ? 'px-2 py-1 text-xs' : 'px-3 py-1.5'"
      translate="no"
    >
      <Cpu class="flex-shrink-0 text-violet-400" :class="compact ? 'w-3 h-3' : 'w-4 h-4'" />
      <span class="truncate" :class="compact ? 'max-w-[80px]' : 'max-w-[120px]'">{{ selectedModelLabel }}</span>
      <ChevronDown class="flex-shrink-0 text-zinc-500 transition-transform" :class="[compact ? 'w-2.5 h-2.5' : 'w-3 h-3', isOpen ? 'rotate-180' : '']" />
    </button>

    <!-- 下拉面板 -->
    <Transition name="dropdown">
      <div
        v-if="isOpen"
        class="absolute top-full left-0 mt-2 w-72 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-700 rounded-xl shadow-2xl shadow-black/5 dark:shadow-black/50 z-50 overflow-hidden"
      >
        <!-- 空状态：未配置任何模型厂商 -->
        <div v-if="!loading && totalModelCount === 0" class="p-6 text-center">
          <div class="w-12 h-12 mx-auto mb-3 rounded-xl bg-violet-50 dark:bg-violet-600/10 flex items-center justify-center">
            <Cpu class="w-6 h-6 text-violet-400" />
          </div>
          <p class="text-sm font-medium text-zinc-700 dark:text-zinc-200 mb-1">未配置模型</p>
          <p class="text-xs text-zinc-400 dark:text-zinc-500 mb-4">请先在设置中添加模型厂商并配置 API Key</p>
          <button
            @click="openSettings"
            class="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium bg-violet-600 text-white rounded-lg hover:bg-violet-700 transition-colors"
          >
            <Settings class="w-3.5 h-3.5" />
            去配置模型
          </button>
        </div>

        <!-- 有模型时的正常面板 -->
        <template v-else>
          <!-- 搜索框 -->
          <div class="p-2 border-b border-zinc-200 dark:border-zinc-800">
            <div class="relative">
              <Search class="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-zinc-500" />
              <input
                ref="searchInput"
                v-model="searchQuery"
                type="text"
                placeholder="搜索模型..."
                class="w-full pl-8 pr-3 py-1.5 bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded-lg text-xs text-zinc-800 dark:text-zinc-200 placeholder-zinc-400 dark:placeholder-zinc-500 focus:outline-none focus:border-violet-600/50"
              />
            </div>
          </div>

          <!-- 模型列表（分 provider） -->
          <div class="p-2 max-h-72 overflow-y-auto">
            <div
              v-for="(models, provider) in filteredModels"
              :key="provider"
              class="mb-1"
            >
              <!-- Provider 分组标题（可折叠） -->
              <button
                @click="toggleProvider(provider)"
                class="w-full flex items-center gap-1.5 px-2 py-1.5 text-xs font-medium text-zinc-500 uppercase tracking-wider hover:text-zinc-700 dark:hover:text-zinc-300 rounded-md transition-colors"
              >
                <ChevronRight
                  class="w-3 h-3 transition-transform"
                  :class="{ 'rotate-90': expandedProviders.has(provider) }"
                />
                {{ provider }}
                <span class="text-zinc-600 normal-case">({{ models.length }})</span>
              </button>

              <!-- 模型列表 -->
              <div v-show="expandedProviders.has(provider)" class="space-y-0.5 ml-2">
                <button
                  v-for="model in models"
                  :key="model"
                  @click="selectModel(model)"
                  class="w-full text-left px-2.5 py-1.5 rounded-lg text-xs transition-all flex items-center justify-between"
                  :class="model === selectedModel
                    ? 'bg-violet-50 dark:bg-violet-600/20 text-violet-700 dark:text-violet-300 border border-violet-300 dark:border-violet-600/30'
                    : 'text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800'"
                >
                  <span class="truncate">{{ formatModelName(model) }}</span>
                  <Check v-if="model === selectedModel" class="w-3.5 h-3.5 text-violet-400 flex-shrink-0" />
                </button>
              </div>
            </div>

            <!-- 无匹配结果 -->
            <div v-if="Object.keys(filteredModels).length === 0 && totalModelCount > 0" class="px-3 py-8 text-xs text-zinc-600 text-center">
              未找到匹配的模型
            </div>
          </div>
        </template>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch, reactive } from 'vue'
import { Cpu, ChevronDown, Check, Search, ChevronRight, Settings } from 'lucide-vue-next'
import { getAvailableModels } from '../api'

const props = defineProps({
  modelValue: { type: String, default: '' },
  compact: { type: Boolean, default: false }
})

const emit = defineEmits(['update:modelValue'])

const isOpen = ref(false)
const loading = ref(false)
const searchQuery = ref('')
const searchInput = ref(null)

const selectedModel = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const selectedModelLabel = computed(() => {
  if (!selectedModel.value || totalModelCount.value === 0) return '选择模型'
  return formatModelName(selectedModel.value)
})

const availableModels = ref({})
const expandedProviders = reactive(new Set())

const totalModelCount = computed(() => {
  return Object.values(availableModels.value).reduce((sum, models) => sum + models.length, 0)
})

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
    'qwen2.5:7b-instruct-q4_K_M': 'Qwen2.5-7B (本地)',
    'qwen3.5:0.8b': 'Qwen3.5-0.8B (本地)'
  }
  return nameMap[model] || model
}

// 搜索过滤
const filteredModels = computed(() => {
  const q = searchQuery.value.toLowerCase().trim()
  if (!q) return availableModels.value

  const result = {}
  for (const [provider, models] of Object.entries(availableModels.value)) {
    const matched = models.filter(m => {
      return m.toLowerCase().includes(q) ||
        formatModelName(m).toLowerCase().includes(q) ||
        provider.toLowerCase().includes(q)
    })
    if (matched.length > 0) result[provider] = matched
  }
  return result
})

function toggleProvider(provider) {
  if (expandedProviders.has(provider)) {
    expandedProviders.delete(provider)
  } else {
    expandedProviders.add(provider)
  }
}

function selectModel(model) {
  selectedModel.value = model
  isOpen.value = false
  searchQuery.value = ''
}

function closeDropdown() {
  isOpen.value = false
  searchQuery.value = ''
}

function openSettings() {
  isOpen.value = false
  window.dispatchEvent(new CustomEvent('open-settings'))
}

async function loadModels() {
  loading.value = true
  try {
    const response = await getAvailableModels('chat')
    availableModels.value = response.models || {}
    Object.keys(availableModels.value).forEach(k => expandedProviders.add(k))
    // 如果 localStorage 中的模型不在列表里，清空
    if (selectedModel.value && totalModelCount.value > 0) {
      const allModels = Object.values(availableModels.value).flat()
      if (!allModels.includes(selectedModel.value)) {
        selectedModel.value = allModels[0] || ''
      }
    }
  } catch {
    availableModels.value = {}
  } finally {
    loading.value = false
  }
}

// 打开时聚焦搜索框
watch(isOpen, async (val) => {
  if (val) {
    await nextTick()
    if (searchInput.value) searchInput.value.focus()
  }
})

// 监听厂商配置变更，自动刷新
function onProviderChanged() {
  loadModels()
}

// 监听设置中默认模型变更
function onSettingsChanged(e) {
  const detail = e.detail || {}
  if (detail.defaultModel !== undefined) {
    selectedModel.value = detail.defaultModel
  }
}

onMounted(() => {
  loadModels()
  window.addEventListener('provider-configured', onProviderChanged)
  window.addEventListener('settings-changed', onSettingsChanged)
})

onUnmounted(() => {
  window.removeEventListener('provider-configured', onProviderChanged)
  window.removeEventListener('settings-changed', onSettingsChanged)
})

// 点击外部关闭
const vClickOutside = {
  mounted(el, binding) {
    el._clickOutside = (event) => {
      if (!(el === event.target || el.contains(event.target))) {
        binding.value()
      }
    }
    document.addEventListener('click', el._clickOutside)
  },
  unmounted(el) {
    document.removeEventListener('click', el._clickOutside)
  }
}
</script>

<style scoped>
.dropdown-enter-active, .dropdown-leave-active {
  transition: all 0.15s ease;
}
.dropdown-enter-from, .dropdown-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.97);
}
</style>
