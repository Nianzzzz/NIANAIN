import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8001'

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
apiClient.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => {
    return response.data
  },
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error)
  }
)

// 问答接口
export async function askQuestion(question, options = {}) {
  const { use_hyde = true, use_rerank = true, top_k = 5 } = options

  const response = await apiClient.post('/api/v1/ask', {
    question,
    use_hyde,
    use_rerank,
    top_k
  })

  return response
}

// 健康检查
export async function healthCheck() {
  return apiClient.get('/api/v1/health')
}

// 获取统计信息
export async function getStats() {
  return apiClient.get('/api/v1/stats')
}

export default apiClient