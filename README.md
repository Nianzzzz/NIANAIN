# NIANAIN - AI 学习与面试准备 RAG 知识库系统

私有化部署的 AI 学习与开发平台，支持多云端大模型（阿里云百炼、DeepSeek、NVIDIA NIM）。

## 功能特性

- **多云端模型支持**：阿里云百炼（Qwen）、DeepSeek、NVIDIA NIM（Kimi/GLM）
- **三级防线检索**：Redis 缓存 → MySQL FAQ → Milvus 向量检索
- **用户认证**：JWT Token 鉴权，支持注册/登录
- **推理过程展示**：支持思考模型（如 Kimi-K2-Thinking）的推理过程折叠展示

## 快速启动

### 1. 环境准备

确保本地已安装：
- Python 3.11+
- MySQL 8.0+
- Redis
- Milvus 2.3+

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，填入 API Key：

```bash
cp .env.example .env
```

编辑 `.env`：
```env
DASHSCOPE_API_KEY=your_key_here
DEEPSEEK_API_KEY=your_key_here
NVIDIA_API_KEY=your_key_here
JWT_SECRET=your_secret_key
```

### 3. 启动服务

**Windows:**
```bash
start_local.bat
```

**手动启动:**
```bash
# 后端
python main.py

# 前端（新终端）
cd frontend
npm run dev
```

### 4. 访问

- 后端 API: http://localhost:8001
- API 文档: http://localhost:8001/docs
- 前端页面: http://localhost:5174

## Docker 部署（可选）

```bash
# 构建并启动
docker-compose up --build -d

# 查看日志
docker-compose logs -f backend

# 停止
docker-compose down
```

## 项目结构

```
NIANAIN/
├── backend/               # FastAPI 后端
│   ├── api/              # API 路由和认证
│   ├── core/             # 配置管理
│   ├── database/         # 数据库模型和客户端
│   └── rag/              # RAG 核心模块
├── frontend/             # Vue 3 前端
│   └── src/
│       ├── components/   # 组件
│       └── api.js        # API 调用
├── data/                 # 知识库文档
├── logs/                 # 日志文件
├── docker-compose.yml    # Docker 配置
└── requirements.txt      # Python 依赖
```

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/register` | POST | 用户注册 |
| `/api/v1/login` | POST | 用户登录 |
| `/api/v1/ask` | POST | 问答（需认证） |
| `/api/v1/models` | GET | 获取可用模型列表 |
| `/api/v1/health` | GET | 健康检查 |

## 支持的模型

**阿里云百炼：**
- qwen-max, qwen3-max
- qwen3.5-flash, qwen3.5-plus
- qwen-turbo, qwen-plus

**DeepSeek：**
- deepseek-chat
- deepseek-reasoner
- deepseek-coder

**NVIDIA NIM：**
- moonshotai/kimi-k2-thinking
- kimi-k2.5, glm-5.1
- qwen3.5-122b-a10b

## 技术栈

- **后端**: FastAPI + SQLAlchemy + LangChain
- **前端**: Vue 3 + Vite + Tailwind CSS
- **向量数据库**: Milvus
- **缓存**: Redis
- **数据库**: MySQL

## License

MIT
