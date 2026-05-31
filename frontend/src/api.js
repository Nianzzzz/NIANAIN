/**
 * NIANAIN 前端 API 调用层
 * 支持认证和多模型选择
 */

const API_BASE_URL = '/api/v1'

// 存储 token
let authToken = localStorage.getItem('nianain_token') || null

/**
 * 设置认证 token
 * @param {string} token - JWT token
 */
export function setAuthToken(token) {
  authToken = token
  localStorage.setItem('nianain_token', token)
}

/**
 * 清除认证 token
 */
export function clearAuthToken() {
  authToken = null
  localStorage.removeItem('nianain_token')
}

/**
 * 获取当前 token
 */
export function getAuthToken() {
  return authToken
}

/**
 * 检查是否已登录
 */
export function isAuthenticated() {
  return !!authToken
}

/**
 * 获取请求 headers
 */
function getHeaders() {
  const headers = {
    'Content-Type': 'application/json'
  }
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`
  }
  return headers
}

/**
 * 处理 API 响应
 */
async function handleResponse(response) {
  if (!response.ok) {
    let errorMsg = '请求失败'
    try {
      const error = await response.json()
      if (typeof error.detail === 'string') {
        errorMsg = error.detail
      } else if (Array.isArray(error.detail)) {
        errorMsg = error.detail.map(e => e.msg || JSON.stringify(e)).join('; ')
      } else if (error.message) {
        errorMsg = error.message
      }
    } catch {
      errorMsg = `请求失败 (${response.status})`
    }
    if (response.status === 401) {
      clearAuthToken()
      throw new Error('登录已过期，请重新登录')
    }
    throw new Error(errorMsg)
  }
  return await response.json()
}

/**
 * 用户注册
 * @param {Object} data - { username, email, password, nickname }
 */
export async function register(data) {
  const response = await fetch(`${API_BASE_URL}/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  const result = await handleResponse(response)
  if (result.access_token) {
    setAuthToken(result.access_token)
  }
  return result
}

/**
 * 用户登录
 * @param {Object} data - { username_or_email, password }
 */
export async function login(data) {
  const response = await fetch(`${API_BASE_URL}/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  const result = await handleResponse(response)
  if (result.access_token) {
    setAuthToken(result.access_token)
  }
  return result
}

/**
 * 获取当前用户信息
 */
export async function getCurrentUser() {
  const response = await fetch(`${API_BASE_URL}/me`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

/**
 * 获取可用模型列表
 */
export async function getAvailableModels(type = null) {
  const url = type ? `${API_BASE_URL}/models?type=${type}` : `${API_BASE_URL}/models`
  const response = await fetch(url, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

/**
 * 发送问答请求
 * @param {string} question - 用户问题
 * @param {string} modelName - 使用的模型名称
 * @returns {Promise<Object>} - 后端响应
 */
export async function askQuestion(question, modelName = 'qwen-max') {
  const response = await fetch(`${API_BASE_URL}/ask`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify({
      question: question,
      model_name: modelName,
      use_hyde: true,
      use_rerank: true,
      top_k: 5
    })
  })
  return handleResponse(response)
}

/**
 * 流式问答请求（SSE）
 * @param {string} question - 用户问题
 * @param {string} modelName - 使用的模型名称
 * @param {Object} callbacks - { onToken, onDone, onEnd, onError }
 * @returns {Promise<void>}
 */
export async function askQuestionStream(question, modelName = 'qwen-max', webSearch = false, kbEnabled = false, callbacks = {}, signal = null, history = []) {
  const { onToken, onDone, onEnd, onError, onSuggestions } = callbacks

  const fetchOptions = {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify({
      question,
      model_name: modelName,
      use_hyde: true,
      use_rerank: true,
      top_k: 5,
      web_search: webSearch,
      kb_enabled: kbEnabled,
      history: history
    })
  }
  if (signal) fetchOptions.signal = signal

  const response = await fetch(`${API_BASE_URL}/ask/stream`, fetchOptions)

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    if (response.status === 401) {
      clearAuthToken()
      throw new Error('登录已过期，请重新登录')
    }
    throw new Error(error.detail || '请求失败')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6))
            switch (data.type) {
              case 'done':
                onDone?.(data)
                break
              case 'token':
                onToken?.(data)
                break
              case 'suggestions':
                onSuggestions?.(data)
                break
              case 'end':
                onEnd?.(data)
                break
              case 'error':
                onError?.(data)
                break
            }
          } catch {
            // skip malformed JSON lines
          }
        }
      }
    }
  } catch (e) {
    if (e.name === 'AbortError') return // 用户主动停止，静默退出
    throw e
  }
}

/**
 * 健康检查
 */
export async function healthCheck() {
  const response = await fetch(`${API_BASE_URL}/health`)
  return handleResponse(response)
}

// ============================================================
//  知识库管理 API
// ============================================================

/**
 * 上传文档到知识库
 * @param {File} file
 */
export async function uploadDocument(file) {
  const formData = new FormData()
  formData.append('file', file)
  const headers = {}
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`
  }
  const response = await fetch(`${API_BASE_URL}/documents/upload`, {
    method: 'POST',
    headers,
    body: formData
  })
  return handleResponse(response)
}

/**
 * 获取文档列表
 */
export async function listDocuments() {
  const response = await fetch(`${API_BASE_URL}/documents`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

/**
 * 删除文档
 * @param {string} docId
 */
export async function deleteDocument(docId) {
  const response = await fetch(`${API_BASE_URL}/documents/${docId}`, {
    method: 'DELETE',
    headers: getHeaders()
  })
  return handleResponse(response)
}

/**
 * 获取文档切块详情
 * @param {string} docId
 */
export async function getDocumentChunks(docId) {
  const response = await fetch(`${API_BASE_URL}/documents/${docId}/chunks`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

// ============================================================
//  对话历史持久化（localStorage，按用户ID隔离）
// ============================================================

const MAX_SESSIONS = 50
const MAX_MESSAGES_PER_SESSION = 100

function getStorageKey(userId) {
  return `nianain_history_${userId}`
}

/**
 * 保存对话历史到 localStorage
 * @param {number|string} userId
 * @param {Array} sessions
 * @param {Object} messages - { [sessionId]: messageArray }
 */
export function saveChatHistory(userId, sessions, messages) {
  try {
    // 限制会话数量
    const trimmed = sessions.slice(0, MAX_SESSIONS)
    // 限制每会话消息数量
    const trimmedMessages = {}
    for (const s of trimmed) {
      const msgs = messages[s.id] || []
      trimmedMessages[s.id] = msgs.slice(-MAX_MESSAGES_PER_SESSION)
    }
    const payload = { sessions: trimmed, messages: trimmedMessages, updatedAt: Date.now() }
    localStorage.setItem(getStorageKey(userId), JSON.stringify(payload))
  } catch (e) {
    console.warn('保存历史记录失败:', e)
  }
}

/**
 * 从 localStorage 加载对话历史
 * @param {number|string} userId
 * @returns {{ sessions: Array, messages: Object }}
 */
export function loadChatHistory(userId) {
  try {
    const raw = localStorage.getItem(getStorageKey(userId))
    if (!raw) return { sessions: [], messages: {} }
    const parsed = JSON.parse(raw)
    return {
      sessions: parsed.sessions || [],
      messages: parsed.messages || {}
    }
  } catch (e) {
    console.warn('加载历史记录失败:', e)
    return { sessions: [], messages: {} }
  }
}

// ============================================================
//  系统配置 API
// ============================================================

export async function getSettings() {
  const response = await fetch(`${API_BASE_URL}/settings`, { headers: getHeaders() })
  return handleResponse(response)
}

export async function updateSettings(settings) {
  const response = await fetch(`${API_BASE_URL}/settings`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify(settings)
  })
  return handleResponse(response)
}

export async function resetSettings() {
  const response = await fetch(`${API_BASE_URL}/settings/reset`, {
    method: 'POST',
    headers: getHeaders()
  })
  return handleResponse(response)
}

// ============================================================
//  笔记管理 API
// ============================================================

export async function createNote(data) {
  const response = await fetch(`${API_BASE_URL}/notes`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify(data)
  })
  return handleResponse(response)
}

export async function listNotes() {
  const response = await fetch(`${API_BASE_URL}/notes`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

export async function deleteNote(noteId) {
  const response = await fetch(`${API_BASE_URL}/notes/${noteId}`, {
    method: 'DELETE',
    headers: getHeaders()
  })
  return handleResponse(response)
}

export async function updateNote(noteId, data) {
  const response = await fetch(`${API_BASE_URL}/notes/${noteId}`, {
    method: 'PUT',
    headers: getHeaders(),
    body: JSON.stringify(data)
  })
  return handleResponse(response)
}

export async function importNoteToKb(noteId, kbId) {
  const response = await fetch(`${API_BASE_URL}/notes/${noteId}/to-kb`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify({ kb_id: kbId })
  })
  return handleResponse(response)
}

/**
 * 清除指定用户的对话历史
 */
export function clearChatHistory(userId) {
  localStorage.removeItem(getStorageKey(userId))
}

// ============================================================
//  模型厂商管理 API
// ============================================================

/**
 * 获取所有厂商列表 + 配置状态
 */
export async function getProviders() {
  const response = await fetch(`${API_BASE_URL}/providers`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

/**
 * 配置厂商 API Key
 * @param {string} providerId
 * @param {string} apiKey
 * @param {string} [baseUrl]
 */
export async function configureProvider(providerId, apiKey, baseUrl = null) {
  const body = { api_key: apiKey }
  if (baseUrl) body.base_url = baseUrl
  const response = await fetch(`${API_BASE_URL}/providers/${providerId}/configure`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify(body)
  })
  return handleResponse(response)
}

/**
 * 移除厂商配置
 * @param {string} providerId
 */
export async function deleteProvider(providerId) {
  const response = await fetch(`${API_BASE_URL}/providers/${providerId}`, {
    method: 'DELETE',
    headers: getHeaders()
  })
  return handleResponse(response)
}

// ============================================================
//  Tavily 搜索配置 API
// ============================================================

/**
 * 保存 Tavily API Key
 * @param {string} apiKey
 */
export async function saveTavilyKey(apiKey) {
  const response = await fetch(`${API_BASE_URL}/settings/tavily`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify({ api_key: apiKey })
  })
  return handleResponse(response)
}

/**
 * 检查 Tavily 配置状态
 */
export async function getTavilyStatus() {
  const response = await fetch(`${API_BASE_URL}/settings/tavily/status`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

// ============================================================
//  切块向导 API
// ============================================================

/**
 * 获取可用的切块策略列表
 */
export async function getChunkStrategies() {
  const response = await fetch(`${API_BASE_URL}/documents/strategies`, {
    headers: getHeaders()
  })
  return handleResponse(response)
}

/**
 * 上传文件并预览切块结果
 * @param {File} file
 * @param {string} chunkStrategy
 * @param {Object} params - { chunk_size, parent_chunk_size, chunk_overlap }
 */
export async function previewChunks(file, chunkStrategy = 'naive', params = {}) {
  const formData = new FormData()
  formData.append('file', file)
  const headers = {}
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`
  }
  const queryParams = new URLSearchParams({
    chunk_strategy: chunkStrategy,
    chunk_size: params.chunk_size || 640,
    parent_chunk_size: params.parent_chunk_size || 2048,
    chunk_overlap: params.chunk_overlap || 150
  })
  const response = await fetch(`${API_BASE_URL}/documents/preview-chunks?${queryParams}`, {
    method: 'POST',
    headers,
    body: formData
  })
  return handleResponse(response)
}

/**
 * 确认入库
 * @param {Object} params - { temp_file, file_name, chunk_strategy, chunk_size, parent_chunk_size, chunk_overlap }
 */
export async function confirmIngest(params) {
  const response = await fetch(`${API_BASE_URL}/documents/confirm-ingest`, {
    method: 'POST',
    headers: getHeaders(),
    body: JSON.stringify(params)
  })
  return handleResponse(response)
}

/**
 * 获取当前用户ID（从 token 中解析）
 */
export function getUserIdFromToken() {
  const token = getAuthToken()
  if (!token) return null
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    return payload.sub
  } catch {
    return null
  }
}

// ============================================================
//  知识库配置 API
// ============================================================

export async function getKbConfig() {
  const response = await fetch(`${API_BASE_URL}/kb/config`, { headers: getHeaders() })
  return handleResponse(response)
}

export async function listKnowledgeBases() {
  const response = await fetch(`${API_BASE_URL}/kb/list`, { headers: getHeaders() })
  return handleResponse(response)
}

export async function setKbConfig(data) {
  const response = await fetch(`${API_BASE_URL}/kb/config`, {
    method: 'PUT',
    headers: getHeaders(),
    body: JSON.stringify(data)
  })
  return handleResponse(response)
}
