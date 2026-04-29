<template>
  <div class="h-screen flex" :class="appBgClass">
    <!-- 未登录 -->
    <template v-if="!isLoggedIn">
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
        :last-response-time="lastResponseTime"
        :user="currentUser"
  :active-panel="activePanel"
        @send="handleSend"
        @toggle-right-panel="toggleRightPanel"
        @logout="handleLogout"
        @upload="handleUploadDoc"
  @open-kb="openKnowledgeBase"
  @open-notes="openNotes"
  @open-settings="openSettings"
      />

      <!-- 右侧面板（知识库 / 设置） -->
      <RightPanel
        :visible="rightPanelOpen"
        :active-tab="rightPanelTab"
        :theme="currentTheme"
        :default-model="defaultModel"
        :user="currentUser"
        @close="rightPanelOpen = false"
        @update:tab="rightPanelTab = $event"
        @update:theme="applyTheme"
        @update:default-model="onDefaultModelChange"
        @upload-doc="handleUploadDoc"
      />

      <NotesPanel
        :visible="notesPanelOpen"
        :session-id="currentSessionId"
        @close="notesPanelOpen = false"
      />
    </template>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted } from 'vue'
import Sidebar from './components/Sidebar.vue'
import ChatWindow from './components/ChatWindow.vue'
import AuthModal from './components/AuthModal.vue'
import RightPanel from './components/RightPanel.vue'
import NotesPanel from './components/NotesPanel.vue'
import {
  askQuestionStream, isAuthenticated, getCurrentUser, clearAuthToken,
  saveChatHistory, loadChatHistory, getUserIdFromToken, uploadDocument
} from './api'

// ========== 认证状态 ==========
const currentUser = ref(null)
const isLoggedIn = ref(false)
const defaultModel = ref(localStorage.getItem('nianain_default_model') || 'qwen-max')
const currentTheme = ref(localStorage.getItem('nianain_theme') || 'dark')

onMounted(async () => {
  applyTheme(localStorage.getItem('nianain_theme') || 'dark')
  if (isAuthenticated()) {
    try {
      const user = await getCurrentUser()
      currentUser.value = user
      isLoggedIn.value = true
      restoreHistory()
      // 登录后如果没有历史会话，自动创建
      if (sessions.value.length === 0) {
        createNewChat()
      }
    } catch {
      clearAuthToken()
      isLoggedIn.value = false
    }
  }
})

function onAuthSuccess(result) {
  currentUser.value = result.user
  isLoggedIn.value = true
  applyTheme(localStorage.getItem('nianain_theme') || 'dark')
  // 先恢复历史，无历史才创建新会话
  restoreHistory()
  if (sessions.value.length === 0) {
    createNewChat()
  }
}

function handleLogout() {
  clearAuthToken()
  currentUser.value = null
  isLoggedIn.value = false
  sessions.value = []
  currentSessionId.value = null
  Object.keys(messages).forEach(key => delete messages[key])
  rightPanelOpen.value = false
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
const rightPanelOpen = ref(false)
const rightPanelTab = ref('knowledge')
const notesPanelOpen = ref(false)

const activePanel = computed(() => {
  if (rightPanelOpen.value) return rightPanelTab.value
  if (notesPanelOpen.value) return 'notes'
  return ''
})

function openKnowledgeBase() {
  rightPanelOpen.value = true
  rightPanelTab.value = 'knowledge'
}

function openNotes() {
  notesPanelOpen.value = true
}

function openSettings() {
  notesPanelOpen.value = false
  rightPanelOpen.value = true
  rightPanelTab.value = 'settings'
}

function toggleRightPanel() {
  if (rightPanelOpen.value) {
    rightPanelOpen.value = false
  } else {
    rightPanelOpen.value = true
    rightPanelTab.value = 'knowledge'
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
  const newId = Date.now()
  sessions.value.unshift({ id: newId, title: '新对话' })
  messages[newId] = []
  currentSessionId.value = newId
}

function selectSession(id) {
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
// 客户端流式缓冲区：逐字释放，实现打字机效果
let streamQueue = []
let streamTimer = null

function startStreamRender(targetMsg) {
  if (streamTimer) return
  streamTimer = setInterval(() => {
    if (streamQueue.length > 0) {
      targetMsg.content += streamQueue.shift()
    } else {
      clearInterval(streamTimer)
      streamTimer = null
    }
  }, 25)
}

function flushStream(targetMsg) {
  if (streamTimer) { clearInterval(streamTimer); streamTimer = null }
  if (streamQueue.length > 0) {
    targetMsg.content += streamQueue.join('')
    streamQueue = []
  }
}

async function handleSend(text, selectedModel, webSearch = false, kbEnabled = true) {
  if (!currentSessionId.value) return

  const model = selectedModel || defaultModel.value
  const userMsg = { role: 'user', content: text }
  messages[currentSessionId.value].push(userMsg)

  if (currentSession.value?.title === '新对话') {
    currentSession.value.title = text.slice(0, 20) + (text.length > 20 ? '...' : '')
  }

  const assistantMsg = { role: 'assistant', content: '', sources: [] }
  messages[currentSessionId.value].push(assistantMsg)

  isLoading.value = true
  const startTime = performance.now()

  try {
    await askQuestionStream(text, model, webSearch, kbEnabled, {
      onToken(data) {
        for (const ch of data.content) streamQueue.push(ch)
        startStreamRender(assistantMsg)
      },
      onDone(data) {
        if (data.sources) assistantMsg.sources = data.sources
        assistantMsg.intent = data.intent
      },
      onEnd(data) {
        flushStream(assistantMsg)
        assistantMsg.model_used = data.model_used || model
        lastResponseTime.value = performance.now() - startTime
      },
      onError(data) {
        flushStream(assistantMsg)
        assistantMsg.content = data.content || '流式输出错误'
      }
    })
  } catch (error) {
    flushStream(assistantMsg)
    assistantMsg.content = `抱歉，发生错误：${error.message || '未知错误'}`
    if (error.message && error.message.includes('登录已过期')) {
      handleLogout()
    }
  } finally {
    isLoading.value = false
    persistHistory()
  }
}

function onDefaultModelChange(model) {
  defaultModel.value = model
}

// ========== 知识库 ==========
async function handleUploadDoc(file) {
  try {
    const result = await uploadDocument(file)
    console.log('Upload result:', result)
  } catch (e) {
    console.error('Upload failed:', e)
  }
}
</script>
