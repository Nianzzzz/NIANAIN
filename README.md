# NIANAIN - AI 学习与面试准备 RAG 知识库系统

私有化部署的 AI 学习与开发平台，支持多云端大模型（阿里云百炼、DeepSeek、NVIDIA NIM）。

## 功能特性

- **多云端模型支持**：阿里云百炼（Qwen）、DeepSeek、NVIDIA NIM（Kimi/GLM）
- **三级防线检索**：Redis 缓存 → MySQL FAQ → Milvus 向量检索
- **用户认证**：JWT Token 鉴权，支持注册/登录
- **推理过程展示**：支持思考模型（如 Kimi-K2-Thinking）的推理过程折叠展示

## 快速启动

### 方式一：Docker 一键部署（推荐）

#### 1. 环境准备

确保已安装 Docker 和 Docker Compose。

#### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入你的 API Key：

```env
# 阿里云百炼 API
DASHSCOPE_API_KEY=your_dashscope_api_key_here

# DeepSeek API
DEEPSEEK_API_KEY=your_deepseek_api_key_here

# NVIDIA API
NVIDIA_API_KEY=your_nvidia_api_key_here

# JWT 密钥（生产环境请修改为强密钥）
JWT_SECRET=your_jwt_secret_key_here
```

#### 3. 启动服务

```bash
# 构建并启动（后台运行）
docker-compose up --build -d

# 查看启动状态
docker-compose ps

# 查看日志
docker-compose logs -f backend
```

#### 4. 访问

- 前端页面: http://localhost
- 后端 API: http://localhost:8001
- API 文档: http://localhost:8001/docs

#### 5. 停止服务

```bash
# 停止并保留数据
docker-compose down

# 停止并删除数据（慎用）
docker-compose down -v
```

---

### 方式二：本地开发

#### 1. 环境准备

- Python 3.11+
- Node.js 18+
- MySQL 8.0+
- Redis
- Milvus 2.3+

#### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，配置本地数据库连接和 API Key。

#### 3. 启动服务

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

#### 4. 访问

- 前端页面: http://localhost:5174
- 后端 API: http://localhost:8001
- API 文档: http://localhost:8001/docs

---

## 项目结构

```
NIANAIN/
├── api/                   # API 路由和认证
├── core/                  # 配置管理
├── database/              # 数据库模型和客户端
├── rag/                   # RAG 核心模块
├── frontend/              # Vue 3 前端
│   └── src/
│       ├── components/    # 组件
│       └── api.js         # API 调用
├── data/                  # 知识库文档
├── scripts/               # 辅助脚本
├── docker-compose.yml     # Docker 配置
├── Dockerfile.backend     # 后端镜像
├── Dockerfile.frontend    # 前端镜像
├── nginx.conf             # Nginx 配置
└── requirements.txt       # Python 依赖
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
- **容器化**: Docker + Docker Compose

## License

MIT
