<template>
  <div class="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50">
    <div class="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-2xl p-8 w-full max-w-md shadow-2xl shadow-black/5 dark:shadow-black/50">
      <!-- Logo -->
      <div class="text-center mb-8">
        <div class="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-violet-600 to-purple-600 rounded-2xl flex items-center justify-center shadow-lg shadow-violet-600/20">
          <Bot class="w-8 h-8 text-white" />
        </div>
        <h2 class="text-2xl font-bold text-zinc-800 dark:text-zinc-100">{{ isLogin ? '登录' : '注册' }}</h2>
        <p class="text-zinc-500 mt-1">{{ isLogin ? '欢迎回来，继续您的学习之旅' : '创建账号，开启 AI 学习之旅' }}</p>
      </div>

      <!-- 错误提示 -->
      <div v-if="error" class="mb-4 p-3 bg-red-500/10 border border-red-500/20 rounded-xl text-red-400 text-sm">
        {{ error }}
      </div>

      <!-- 表单 -->
      <form @submit.prevent="handleSubmit" class="space-y-4">
        <!-- 用户名 -->
        <div>
          <label class="block text-sm font-medium text-zinc-500 dark:text-zinc-400 mb-1.5">
            {{ isLogin ? '用户名或邮箱' : '用户名' }}
          </label>
          <div class="relative">
            <UserIcon class="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-zinc-500" />
            <input
              v-model="form.username"
              type="text"
              required
              :placeholder="isLogin ? '输入用户名或邮箱' : '输入用户名'"
              class="w-full pl-10 pr-4 py-3 bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-violet-600 focus:border-transparent transition-all"
            />
          </div>
        </div>

        <!-- 邮箱（仅注册） -->
        <div v-if="!isLogin">
          <label class="block text-sm font-medium text-zinc-500 dark:text-zinc-400 mb-1.5">邮箱</label>
          <div class="relative">
            <Mail class="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-zinc-500" />
            <input
              v-model="form.email"
              type="email"
              required
              placeholder="输入邮箱地址"
              class="w-full pl-10 pr-4 py-3 bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-violet-600 focus:border-transparent transition-all"
            />
          </div>
        </div>

        <!-- 密码 -->
        <div>
          <label class="block text-sm font-medium text-zinc-500 dark:text-zinc-400 mb-1.5">密码</label>
          <div class="relative">
            <Lock class="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-zinc-500" />
            <input
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              required
              placeholder="输入密码"
              class="w-full pl-10 pr-12 py-3 bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-violet-600 focus:border-transparent transition-all"
            />
            <button
              type="button"
              @click="showPassword = !showPassword"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-400"
            >
              <Eye v-if="!showPassword" class="w-5 h-5" />
              <EyeOff v-else class="w-5 h-5" />
            </button>
          </div>
        </div>

        <!-- 昵称（仅注册） -->
        <div v-if="!isLogin">
          <label class="block text-sm font-medium text-zinc-500 dark:text-zinc-400 mb-1.5">昵称（可选）</label>
          <div class="relative">
            <Smile class="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-zinc-500" />
            <input
              v-model="form.nickname"
              type="text"
              placeholder="输入昵称"
              class="w-full pl-10 pr-4 py-3 bg-zinc-100 dark:bg-zinc-800 border border-zinc-300 dark:border-zinc-700 rounded-xl text-zinc-800 dark:text-zinc-100 placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-violet-600 focus:border-transparent transition-all"
            />
          </div>
        </div>

        <!-- 提交按钮 -->
        <button
          type="submit"
          :disabled="isSubmitting"
          class="w-full py-3 bg-violet-600 hover:bg-violet-500 disabled:bg-zinc-700 disabled:cursor-not-allowed text-white font-medium rounded-xl transition-all hover:scale-[1.02] active:scale-[0.98] shadow-lg shadow-violet-600/25"
        >
          <span v-if="isSubmitting" class="flex items-center justify-center gap-2">
            <Loader2 class="w-5 h-5 animate-spin" />
            {{ isLogin ? '登录中...' : '注册中...' }}
          </span>
          <span v-else>{{ isLogin ? '登录' : '注册' }}</span>
        </button>
      </form>

      <!-- 切换 -->
      <div class="mt-6 text-center">
        <p class="text-zinc-500 text-sm">
          {{ isLogin ? '还没有账号？' : '已有账号？' }}
          <button
            @click="toggleMode"
            class="text-violet-400 hover:text-violet-300 font-medium"
          >
            {{ isLogin ? '立即注册' : '立即登录' }}
          </button>
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { Bot, User as UserIcon, Mail, Lock, Eye, EyeOff, Smile, Loader2 } from 'lucide-vue-next'
import { login, register } from '../api'

const props = defineProps({
  defaultMode: {
    type: String,
    default: 'login' // 'login' or 'register'
  }
})

const emit = defineEmits(['success', 'close'])

const isLogin = ref(props.defaultMode === 'login')
const isSubmitting = ref(false)
const error = ref('')
const showPassword = ref(false)

const form = reactive({
  username: '',
  email: '',
  password: '',
  nickname: ''
})

function toggleMode() {
  isLogin.value = !isLogin.value
  error.value = ''
}

async function handleSubmit() {
  isSubmitting.value = true
  error.value = ''

  try {
    let result
    if (isLogin.value) {
      result = await login({
        username_or_email: form.username,
        password: form.password
      })
    } else {
      result = await register({
        username: form.username,
        email: form.email,
        password: form.password,
        nickname: form.nickname || form.username
      })
    }

    emit('success', result)
  } catch (err) {
    error.value = err.message || (isLogin.value ? '登录失败' : '注册失败')
  } finally {
    isSubmitting.value = false
  }
}
</script>
