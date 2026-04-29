<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="visible" class="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50" @click.self="$emit('close')">
        <div class="bg-zinc-950 border border-zinc-800 rounded-2xl w-full max-w-lg max-h-[85vh] overflow-hidden shadow-2xl shadow-black/50">
          <!-- Header -->
          <div class="flex items-center justify-between px-6 py-4 border-b border-zinc-800">
            <h2 class="text-lg font-semibold text-zinc-100">系统设置</h2>
            <button @click="$emit('close')" class="p-1.5 text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800 rounded-lg transition-colors">
              <X class="w-5 h-5" />
            </button>
          </div>

          <!-- Body -->
          <div class="overflow-y-auto max-h-[calc(85vh-64px)]">
            <!-- 账户信息 -->
            <div class="px-6 py-4 border-b border-zinc-800">
              <h3 class="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">账户信息</h3>
              <div class="flex items-center gap-3">
                <div class="w-10 h-10 bg-gradient-to-br from-violet-600 to-purple-600 rounded-xl flex items-center justify-center shadow-lg shadow-violet-600/20">
                  <User class="w-5 h-5 text-white" />
                </div>
                <div>
                  <p class="text-sm font-medium text-zinc-200">{{ user?.nickname || user?.username || '未知用户' }}</p>
                  <p class="text-xs text-zinc-500">{{ user?.email || '' }}</p>
                </div>
                <span class="ml-auto px-2 py-0.5 text-xs bg-violet-600/20 text-violet-400 rounded-full capitalize">{{ user?.role || 'student' }}</span>
              </div>
            </div>

            <!-- 主题设置 -->
            <div class="px-6 py-4 border-b border-zinc-800">
              <h3 class="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">外观</h3>
              <div class="space-y-2">
                <label class="text-sm text-zinc-300 block mb-2">主题模式</label>
                <div class="grid grid-cols-3 gap-2">
                  <button
                    v-for="opt in themeOptions"
                    :key="opt.value"
                    @click="theme = opt.value"
                    class="flex flex-col items-center gap-1.5 p-3 rounded-xl border text-sm transition-all"
                    :class="theme === opt.value
                      ? 'border-violet-600 bg-violet-600/10 text-violet-300'
                      : 'border-zinc-800 bg-zinc-900 text-zinc-400 hover:border-zinc-700 hover:text-zinc-300'"
                  >
                    <component :is="opt.icon" class="w-5 h-5" />
                    <span>{{ opt.label }}</span>
                  </button>
                </div>
              </div>
            </div>

            <!-- 默认模型 -->
            <div class="px-6 py-4 border-b border-zinc-800">
              <h3 class="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">AI 模型</h3>
              <div class="space-y-2">
                <label class="text-sm text-zinc-300 block">默认模型</label>
                <select
                  v-model="defaultModel"
                  class="w-full px-3 py-2.5 bg-zinc-900 border border-zinc-800 rounded-xl text-zinc-200 text-sm focus:outline-none focus:ring-2 focus:ring-violet-600 transition-all cursor-pointer"
                >
                  <optgroup v-for="(models, provider) in availableModels" :key="provider" :label="provider">
                    <option v-for="m in models" :key="m" :value="m">{{ formatModelName(m) }}</option>
                  </optgroup>
                </select>
                <p class="text-xs text-zinc-600">新对话将默认使用此模型</p>
              </div>
            </div>

            <!-- 关于 -->
            <div class="px-6 py-4 border-b border-zinc-800">
              <h3 class="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">关于</h3>
              <div class="flex items-center justify-between text-sm">
                <span class="text-zinc-400">版本</span>
                <span class="text-zinc-300">v2.0.0</span>
              </div>
            </div>

            <!-- 登出 -->
            <div class="px-6 py-4">
              <button
                @click="confirmLogout"
                class="w-full flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-medium rounded-xl transition-all"
                :class="logoutConfirm
                  ? 'bg-red-600 text-white hover:bg-red-500'
                  : 'bg-red-500/10 text-red-400 hover:bg-red-500/20 border border-red-500/20'"
              >
                <LogOut class="w-4 h-4" />
                {{ logoutConfirm ? '确认退出登录？' : '退出登录' }}
              </button>
              <p v-if="logoutConfirm" class="text-xs text-zinc-500 text-center mt-2">
                再次点击确认退出，或点击其他区域取消
              </p>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { X, User, LogOut, Sun, Moon, Monitor } from 'lucide-vue-next'
import { getAvailableModels } from '../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  user: { type: Object, default: null }
})

const emit = defineEmits(['close', 'logout', 'update:theme', 'update:defaultModel'])

const logoutConfirm = ref(false)
const availableModels = ref({})

const themeOptions = [
  { value: 'dark', label: '深色', icon: Moon },
  { value: 'light', label: '浅色', icon: Sun },
  { value: 'system', label: '跟随系统', icon: Monitor }
]

// 从 localStorage 读取主题和模型设置
const theme = ref(localStorage.getItem('nianain_theme') || 'dark')
const defaultModel = ref(localStorage.getItem('nianain_default_model') || 'qwen-max')

// 持久化主题
watch(theme, (val) => {
  localStorage.setItem('nianain_theme', val)
  emit('update:theme', val)
})

// 持久化默认模型
watch(defaultModel, (val) => {
  localStorage.setItem('nianain_default_model', val)
  emit('update:defaultModel', val)
})

function confirmLogout() {
  if (logoutConfirm.value) {
    emit('logout')
    logoutConfirm.value = false
  } else {
    logoutConfirm.value = true
    // 3秒后重置确认状态
    setTimeout(() => { logoutConfirm.value = false }, 3000)
  }
}

// 当 modal 关闭时重置确认状态
watch(() => props.visible, (val) => {
  if (!val) logoutConfirm.value = false
})

function formatModelName(model) {
  const nameMap = {
    'qwen-max': 'Qwen-Max', 'qwen3-max': 'Qwen3-Max',
    'qwen3.5-flash': 'Qwen3.5-Flash', 'qwen3.5-plus': 'Qwen3.5-Plus',
    'qwen-turbo': 'Qwen-Turbo', 'qwen-plus': 'Qwen-Plus', 'qwen-long': 'Qwen-Long',
    'deepseek-chat': 'DeepSeek-Chat', 'deepseek-reasoner': 'DeepSeek-Reasoner',
    'deepseek-coder': 'DeepSeek-Coder', 'deepseek-v3': 'DeepSeek-V3',
    'deepseek-v3.2': 'DeepSeek-V3.2',
    'moonshotai/kimi-k2-thinking': 'Kimi-K2-Thinking', 'kimi-k2.5': 'Kimi-K2.5',
    'minimax-2.7': 'MiniMax-2.7', 'glm-5.1': 'GLM-5.1',
    'qwen3.5-122b-a10b': 'Qwen3.5-122B',
    'nvidia/llama-3.1-nemotron-70b-instruct': 'Llama-3.1-Nemotron'
  }
  return nameMap[model] || model
}

onMounted(async () => {
  try {
    const response = await getAvailableModels()
    availableModels.value = response.models || {}
  } catch {
    availableModels.value = {
      '阿里云百炼': ['qwen-max', 'qwen3.5-flash', 'qwen3.5-plus', 'qwen-turbo'],
      'DeepSeek': ['deepseek-chat', 'deepseek-reasoner', 'deepseek-v3'],
      'NVIDIA NIM': ['moonshotai/kimi-k2-thinking', 'kimi-k2.5', 'glm-5.1']
    }
  }
})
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
