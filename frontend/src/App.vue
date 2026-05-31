<template>
  <div class="h-screen flex" :class="appBgClass">
    <!-- 加载中 -->
    <template v-if="authChecking">
      <div class="flex-1 flex items-center justify-center">
        <div class="w-8 h-8 border-2 border-violet-600 border-t-transparent rounded-full animate-spin"></div>
      </div>
    </template>

    <!-- 未登录 -->
    <template v-else-if="!isLoggedIn">
      <AuthModal @success="onAuthSuccess" />
    </template>

    <!-- 已登录 -->
    <template v-else>
      <!-- 左侧边栏 -->
      <Sidebar
        :sessions="sessions"
        :current-session-id="currentSessionId"
        :collapsed="sidebarCollapsed" :user="currentUser"
        @new-chat="createNewChat"
        @select-session="selectSession"
        @toggle-collapse="sidebarCollapsed = !sidebarCollapsed"
        @delete-session="deleteSession"
  @logout="handleLogout"
      />

      <!-- 右侧主聊天区 -->
      <ChatWindow
        :title="currentSession?.title || '新对话'"
        :messages="currentMessages"
        :is-loading="isLoading"
        :is-streaming="isStreaming"
        :last-response-time="lastResponseTime"
        :user="currentUser"
        :active-panel="activePanel"
        @send="handleSend"
        @stop="stopGenerating"
        @toggle-right-panel="toggleRightPanel"
        @logout="handleLogout"
        @upload="handleUploadDoc"
        @open-kb="openKnowledgeBase"
        @open-notes="openNotes"
        @open-settings="openSettings"
      />

      <!-- 右侧面板（知识库） -->
      <RightPanel
        :visible="rightPanelOpen"
        :user="currentUser"
        @close="rightPanelOpen = false"
        @upload-doc="handleUploadDoc"
      />

      <!-- 设置弹窗 -->
      <SettingsModal
        :visible="settingsModalOpen"
        :user="currentUser"
        @close="settingsModalOpen = false"
        @update:theme="applyTheme"
        @update:default-model="onDefaultModelChange"
        @update:font-size="applyFontSize"
      />

      <NotesPanel
        :visible="notesPanelOpen"
        :session-id="currentSessionId"
        @close="notesPanelOpen = false"
      />

      <!-- 文档入库向导 -->
      <IngestWizard
        :visible="wizardOpen"
        @close="wizardOpen = false"
      />
    </template>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted, watch } from 'vue'
import Sidebar from './components/Sidebar.vue'
import ChatWindow from './components/ChatWindow.vue'
import AuthModal from './components/AuthModal.vue'
import RightPanel from './components/RightPanel.vue'
import NotesPanel from './components/NotesPanel.vue'
import SettingsModal from './components/SettingsModal.vue'
import IngestWizard from './components/IngestWizard.vue'
import {
  askQuestionStream, isAuthenticated, getCurrentUser, clearAuthToken,
  saveChatHistory, loadChatHistory, getUserIdFromToken, uploadDocument
} from './api'

// ========== 认证状态 ==========
const currentUser = ref(null)
const isLoggedIn = ref(false)
const authChecking = ref(true) // token 验证中，防止登录界面闪烁
const authHandled = ref(false) // 防止 onMounted 重复恢复历史
const defaultModel = ref(localStorage.getItem('nianain_default_model') || '')
const currentTheme = ref(localStorage.getItem('nianain_theme') || 'dark')

// 应用字体大小
function applyFontSize(size) {
  const sizes = { small: '14px', medium: '16px', large: '18px' }
  document.documentElement.style.setProperty('--chat-font-size', sizes[size] || '16px')
}
applyFontSize(localStorage.getItem('nianain_font_size') || 'medium')

onMounted(async () => {
  applyTheme(localStorage.getItem('nianain_theme') || 'dark')
  // ModelSelector 空状态点击"去配置模型"时打开设置
  window.addEventListener('open-settings', openSettings)
  if (isAuthenticated()) {
    try {
      const user = await getCurrentUser()
      currentUser.value = user
      isLoggedIn.value = true
      // onAuthSuccess 已处理则跳过（避免覆盖新建的对话）
      if (authHandled.value) { authChecking.value = false; return }
      restoreHistory()
      if (sessions.value.length === 0) {
        createNewChat()
      }
    } catch {
      clearAuthToken()
      isLoggedIn.value = false
    }
  }
  authChecking.value = false
})

function onAuthSuccess(result) {
  // 【关键修复】清除上一次登录的所有配置项（保留用户设置和历史记录）
  const userId = result.user?.id
  const keepKeys = [
    'nianain_token',
    'nianain_theme',
    'nianain_font_size',
    'nianain_show_message_nav',
    'nianain_suggestions',
    'nianain_default_model',
    'nianain_retrieval_model',
    'nianain_retrieval_mode',
    'nianain_vl_model',
    'nianain_rerank_model',
    'nianain_audio_model',
    'nianain_image_model',
    'nianain_coder_model',
    'nianain_kb_enabled',
    'nianain_web_search',
    'nianain_avatar_color',
    'nianain_display_name',
    'nianain_right_panel',
  ]
  if (userId) keepKeys.push(`nianain_history_${userId}`)
  for (let i = localStorage.length - 1; i >= 0; i--) {
    const key = localStorage.key(i)
    if (key && !keepKeys.includes(key)) {
      localStorage.removeItem(key)
    }
  }
  // 重置应用状态
  settingsModalOpen.value = false
  rightPanelOpen.value = false
  notesPanelOpen.value = false
  sessions.value = []
  Object.keys(messages).forEach(k => delete messages[k])
  currentSessionId.value = null
  currentUser.value = result.user
  isLoggedIn.value = true
  authChecking.value = false
  applyTheme(localStorage.getItem('nianain_theme') || 'dark')
  authHandled.value = true
  // 恢复该用户的历史会话，再新建一个对话
  restoreHistory()
  createNewChat()
}

function handleLogout() {
  clearAuthToken()
  // 【关键修复】清除所有用户配置项（保留用户设置）
  const keepKeys = [
    'nianain_theme',
    'nianain_font_size',
    'nianain_show_message_nav',
    'nianain_suggestions',
    'nianain_default_model',
    'nianain_retrieval_model',
    'nianain_retrieval_mode',
    'nianain_vl_model',
    'nianain_rerank_model',
    'nianain_audio_model',
    'nianain_image_model',
    'nianain_coder_model',
    'nianain_kb_enabled',
    'nianain_web_search',
    'nianain_avatar_color',
    'nianain_display_name',
    'nianain_right_panel',
  ]
  for (let i = localStorage.length - 1; i >= 0; i--) {
    const key = localStorage.key(i)
    if (key && !keepKeys.includes(key)) {
      localStorage.removeItem(key)
    }
  }
  // 刷新页面，清除 Teleport 残留 DOM 并回到登录界面
  window.location.reload()
}

// ========== 主题管理 ==========
const isDarkMode = ref(true)
let systemThemeQuery = null

const appBgClass = computed(() => {
  return isDarkMode.value ? 'bg-zinc-900' : 'bg-zinc-100'
})

function applySystemTheme(e) {
  const prefersDark = e.matches
  document.documentElement.classList.toggle('dark', prefersDark)
  isDarkMode.value = prefersDark
}

function applyTheme(theme) {
  currentTheme.value = theme
  localStorage.setItem('nianain_theme', theme)

  if (systemThemeQuery) {
    systemThemeQuery.removeEventListener('change', applySystemTheme)
    systemThemeQuery = null
  }

  const root = document.documentElement
  if (theme === 'light') {
    root.classList.remove('dark')
    isDarkMode.value = false
  } else if (theme === 'dark') {
    root.classList.add('dark')
    isDarkMode.value = true
  } else {
    systemThemeQuery = window.matchMedia('(prefers-color-scheme: dark)')
    applySystemTheme(systemThemeQuery)
    systemThemeQuery.addEventListener('change', applySystemTheme)
  }
}

// ========== 右侧面板 ==========
const rightPanelOpen = ref(localStorage.getItem('nianain_right_panel') === 'true')
const notesPanelOpen = ref(false)
const settingsModalOpen = ref(false)
const wizardOpen = ref(false)

// 持久化右侧面板状态
watch(rightPanelOpen, (val) => {
  localStorage.setItem('nianain_right_panel', val)
})

const activePanel = computed(() => {
  if (rightPanelOpen.value) return 'knowledge'
  if (notesPanelOpen.value) return 'notes'
  return ''
})

function openKnowledgeBase() {
  rightPanelOpen.value = !rightPanelOpen.value
}

function openNotes() {
  notesPanelOpen.value = !notesPanelOpen.value
}

function openSettings() {
  settingsModalOpen.value = true
}

function toggleRightPanel() {
  if (rightPanelOpen.value) {
    rightPanelOpen.value = false
  } else {
    rightPanelOpen.value = true
  }
}

// ========== 会话管理 ==========
const sidebarCollapsed = ref(false)
const sessions = ref([])
const currentSessionId = ref(null)
const currentSession = computed(() =>
  sessions.value.find(s => s.id === currentSessionId.value)
)

const messages = reactive({})
const currentMessages = computed(() =>
  messages[currentSessionId.value] || []
)

const isLoading = ref(false)
const lastResponseTime = ref(null)

function createNewChat() {
  // 清除当前没有消息的空会话
  if (currentSessionId.value && (!messages[currentSessionId.value] || messages[currentSessionId.value].length === 0)) {
    const idx = sessions.value.findIndex(s => s.id === currentSessionId.value)
    if (idx !== -1) {
      sessions.value.splice(idx, 1)
      delete messages[currentSessionId.value]
    }
  }
  const newId = Date.now()
  sessions.value.unshift({ id: newId, title: '新对话' })
  messages[newId] = []
  currentSessionId.value = newId
  persistHistory()
}

function selectSession(id) {
  // 切换前清除当前没有消息的空会话
  if (currentSessionId.value && currentSessionId.value !== id && (!messages[currentSessionId.value] || messages[currentSessionId.value].length === 0)) {
    const idx = sessions.value.findIndex(s => s.id === currentSessionId.value)
    if (idx !== -1) {
      sessions.value.splice(idx, 1)
      delete messages[currentSessionId.value]
    }
  }
  currentSessionId.value = id
}

function deleteSession(id) {
  const idx = sessions.value.findIndex(s => s.id === id)
  if (idx !== -1) {
    sessions.value.splice(idx, 1)
    delete messages[id]
    if (currentSessionId.value === id) {
      currentSessionId.value = sessions.value[0]?.id || null
      if (!currentSessionId.value) createNewChat()
    }
    persistHistory()
  }
}

function persistHistory() {
  const userId = getUserIdFromToken()
  if (userId) {
    saveChatHistory(userId, sessions.value, messages)
  }
}

function restoreHistory() {
  const userId = getUserIdFromToken()
  if (!userId) return
  const { sessions: savedSessions, messages: savedMessages } = loadChatHistory(userId)
  if (savedSessions.length > 0) {
    sessions.value = savedSessions
    Object.assign(messages, savedMessages)
    currentSessionId.value = savedSessions[0].id
  }
}

// ========== 消息处理 ==========
const isStreaming = ref(false)
let abortController = null

function stopGenerating() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  isStreaming.value = false
}

async function handleSend(text, selectedModel, webSearch = false, kbEnabled = false) {
  if (!currentSessionId.value) return

  const model = selectedModel || defaultModel.value
  const userMsg = { role: 'user', content: text }
  messages[currentSessionId.value].push(userMsg)

  // 更新会话标题
  if (currentSession.value?.title === '新对话') {
    currentSession.value.title = text.slice(0, 20) + (text.length > 20 ? '...' : '')
  }

  const assistantMsg = { role: 'assistant', content: '', sources: [] }
  const msgList = messages[currentSessionId.value]
  msgList.push(assistantMsg)
  // 从 reactive 数组取回 proxy 引用，修改属性才能触发 Vue 响应式更新
  const msgRef = msgList[msgList.length - 1]

  isLoading.value = true
  isStreaming.value = true
  abortController = new AbortController()
  const startTime = performance.now()

  // 构建对话历史（排除当前刚添加的 user + assistant 消息）
  const sessionMsgs = messages[currentSessionId.value] || []
  const history = sessionMsgs.slice(0, -2)
    .filter(m => m.role === 'user' || m.role === 'assistant')
    .filter(m => m.content)
    .map(m => ({ role: m.role, content: m.content }))

  try {
    await askQuestionStream(text, model, webSearch, kbEnabled, {
      onToken(data) {
        msgRef.content += data.content
      },
      onDone(data) {
        console.log('[RAG] done event:', JSON.stringify(data))
        if (data.sources && data.sources.length > 0) {
          msgRef.sources = data.sources
        }
        msgRef.intent = data.intent
      },
      onSuggestions(data) {
        if (localStorage.getItem('nianain_suggestions') !== 'false') {
          msgRef.suggestions = data.items || []
        }
      },
      onEnd(data) {
        msgRef.model_used = data.model_used || model
        lastResponseTime.value = performance.now() - startTime
      },
      onError(data) {
        msgRef.content = data.content || '流式输出错误'
      }
    }, abortController.signal, history)
  } catch (error) {
    if (error.name === 'AbortError') {
      if (!msgRef.content) msgRef.content = '（已停止生成）'
    } else {
      const errMsg = `抱歉，发生错误：${error.message || '未知错误'}`
      msgRef.content = msgRef.content ? msgRef.content + '\n\n' + errMsg : errMsg
      if (error.message && error.message.includes('登录已过期')) {
        handleLogout()
      }
    }
  } finally {
    isLoading.value = false
    isStreaming.value = false
    abortController = null
    persistHistory()
  }
}

function onDefaultModelChange(model) {
  defaultModel.value = model
}

// ========== 知识库 ==========
function handleUploadDoc() {
  wizardOpen.value = true
}
</script>
