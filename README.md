# NIANAIN - AI 大模型学习与面试准备 RAG 知识库系统

私有化部署的 AI 学习与开发平台，支持多云端大模型（阿里云百炼、DeepSeek、NVIDIA NIM）+ 本地 Ollama 模型，具备三级防线检索、父子块向量召回、HyDE 改写、Reranker 精排等完整 RAG 能力。

## 功能特性

- **多模型支持**：阿里云百炼（Qwen）、DeepSeek、NVIDIA NIM、Ollama 本地模型动态切换
- **流式逐字输出**：SSE 实时流式返回，支持中途停止生成
- **实时 Markdown 渲染**：流式输出过程中实时渲染 Markdown、代码高亮、数学公式（KaTeX）
- **对话上下文记忆**：多轮对话自动携带历史上下文，切换模型后仍保持记忆
- **三级防线检索**：Redis 缓存 → MySQL FAQ → Milvus 混合向量检索
- **完整 RAG 链路**：HyDE 假设性文档改写 → BGE-M3 稠密+稀疏混合召回 → BGE-Reranker 精排
- **父子块检索**：子块用于向量检索，命中后溯源父块作为 LLM 上下文，兼顾精度与完整性
- **联网搜索增强**：Tavily 联网搜索 + LLM Query 改写 + 多 Query 并发去重，结果以序号标注引用
- **知识库管理**：文档上传、自动分块、向量化入库，支持 .md .txt .pdf .docx
- **笔记系统**：Markdown 笔记编辑与管理，支持导入知识库
- **用户认证**：JWT Token 鉴权，支持注册/登录
- **思考过程展示**：支持思考模型（如 Kimi-K2-Thinking）的推理过程折叠展示
- **主题与个性化**：深色/浅色主题切换、字体大小调节、默认模型设置

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | FastAPI + SQLAlchemy + LangChain |
| 前端 | Vue 3 + Vite + Tailwind CSS |
| 向量数据库 | Milvus 2.4 |
| 缓存 | Redis 7.2 |
| 关系数据库 | MySQL 8.0 |
| Embedding | BGE-M3（本地） |
| Reranker | BGE-Reranker-Large（本地） |
| 容器化 | Docker + Docker Compose |

## 项目结构

```
NIANAIN/
├── main.py                    # FastAPI 后端入口
├── requirements.txt           # Python 依赖
├── .env.example               # 环境变量模板
│
├── api/                       # API 路由
│   ├── routes.py              # 问答、模型、认证接口
│   ├── kb_routes.py           # 知识库文档管理接口
│   ├── note_routes.py         # 笔记管理接口
│   └── auth.py                # JWT 认证
│
├── core/                      # 核心配置
│   └── config.py              # 全局配置（Pydantic Settings）
│
├── rag/                       # RAG 核心模块
│   ├── retriever.py           # 检索器（HyDE + 混合召回 + Reranker）
│   ├── llm_factory.py         # LLM 工厂（多云端 + Ollama）
│   ├── chunker.py             # 父子块切分器
│   ├── loader.py              # 文档加载器
│   ├── router.py              # 意图识别路由器
│   └── web_search.py          # Tavily 联网搜索
│
├── database/                  # 数据库客户端
│   ├── milvus_client.py       # Milvus 向量数据库
│   ├── mysql_client.py        # MySQL
│   ├── redis_client.py        # Redis 缓存
│   └── models.py              # SQLAlchemy ORM 模型
│
├── frontend/                  # Vue 3 前端
│   ├── src/
│   │   ├── App.vue            # 根组件
│   │   ├── api.js             # API 调用封装
│   │   └── components/        # 12 个 Vue 组件
│   ├── package.json
│   └── vite.config.js
│
├── scripts/                   # 辅助脚本
│   ├── ingest.py              # 数据入库脚本
│   ├── init_db.py             # 数据库初始化
│   └── generate_mock_data.py  # Mock 数据生成
│
├── docker/                    # Docker 部署配置
│   ├── docker-compose.yml     # 服务编排
│   ├── Dockerfile.backend     # 后端镜像
│   ├── Dockerfile.frontend    # 前端镜像
│   └── nginx.conf             # Nginx 配置
│
└── data/                      # 知识库文档（不上传，用户自行准备）
```

## 快速启动

### 方式一：Docker 一键部署（推荐）

#### 1. 环境准备

安装 [Docker](https://docs.docker.com/get-docker/) 和 Docker Compose。

#### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入你的 API Key：

```env
# 至少配置一个 LLM API Key
DASHSCOPE_API_KEY=your_dashscope_api_key_here
DEEPSEEK_API_KEY=your_deepseek_api_key_here
NVIDIA_API_KEY=your_nvidia_api_key_here

# JWT 密钥（生产环境请改为强密钥）
JWT_SECRET=your_jwt_secret_key_here

# Embedding 模型本地路径（Docker 会挂载到容器内）
EMBEDDING_MODEL_PATH=/models/bge-m3
RERANKER_MODEL_PATH=/models/bge-reranker-large
SEGMENTATION_MODEL_PATH=/models/nlp_bert_document-segmentation_chinese-base
```

如需使用本地 Embedding 模型，在 `docker/docker-compose.yml` 中修改模型挂载路径：

```yaml
volumes:
  - "${EMBEDDING_MODEL_DIR:-D:/AI-Models/Embedding}:/models:ro"
```

或设置环境变量 `EMBEDDING_MODEL_DIR` 指向你的模型目录。

#### 3. 启动服务

```bash
cd docker
docker-compose up --build -d
```

#### 4. 访问

| 服务 | 地址 |
|------|------|
| 前端页面 | http://localhost |
| 后端 API | http://localhost:8001 |
| API 文档 | http://localhost:8001/docs |

#### 5. 停止服务

```bash
cd docker

# 停止并保留数据
docker-compose down

# 停止并删除所有数据（慎用）
docker-compose down -v
```

---

### 方式二：本地开发

#### 1. 环境准备

- Python 3.12+
- Node.js 18+
- MySQL 8.0+
- Redis
- Milvus 2.4+（推荐 Docker 启动）

#### 2. 安装依赖

```bash
# 后端依赖
pip install -r requirements.txt

# 前端依赖
cd frontend
npm install
cd ..
```

#### 3. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，配置本地数据库连接和 API Key。

#### 4. 准备知识库数据

将你的 Markdown 文档放入 `data/` 目录，然后运行入库脚本：

```bash
python scripts/ingest.py
```

#### 5. 启动服务

```bash
# 后端
python main.py

# 前端（新终端）
cd frontend
npm run dev
```

#### 6. 访问

| 服务 | 地址 |
|------|------|
| 前端页面 | http://localhost:5174 |
| 后端 API | http://localhost:8001 |

---

## 支持的模型

**阿里云百炼：**
- qwen-max, qwen3-max
- qwen3.5-flash, qwen3.5-plus
- qwen-turbo, qwen-plus, qwen-long

**DeepSeek：**
- deepseek-chat, deepseek-reasoner
- deepseek-v4-flash, deepseek-v4-pro

**NVIDIA NIM：**
- deepseek-ai/deepseek-v4-flash, deepseek-ai/deepseek-v4-pro
- moonshotai/kimi-k2-thinking, moonshotai/kimi-k2.5
- z-ai/glm-5.1, z-ai/glm4.7
- qwen/qwen3.5-122b-a10b, qwen/qwen3.5-397b-a17b

**Ollama 本地模型：**
- 自动发现本机已安装的 Ollama 模型
- 推荐：`qwen2.5:7b-instruct-q4_K_M`（中文效果好，显存占用低）

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/register` | POST | 用户注册 |
| `/api/v1/login` | POST | 用户登录 |
| `/api/v1/ask` | POST | 问答（需认证） |
| `/api/v1/ask/stream` | POST | 流式问答（SSE） |
| `/api/v1/models` | GET | 获取可用模型列表 |
| `/api/v1/health` | GET | 健康检查 |
| `/api/v1/documents` | GET | 知识库文档列表 |
| `/api/v1/documents/upload` | POST | 上传文档到知识库 |
| `/api/v1/notes` | GET/POST | 笔记管理 |

## 环境变量说明

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DASHSCOPE_API_KEY` | 阿里云百炼 API Key | - |
| `DEEPSEEK_API_KEY` | DeepSeek API Key | - |
| `NVIDIA_API_KEY` | NVIDIA NIM API Key | - |
| `TAVILY_API_KEY` | Tavily 联网搜索 Key | - |
| `JWT_SECRET` | JWT 签名密钥 | - |
| `MYSQL_HOST` | MySQL 地址 | localhost |
| `MYSQL_PASSWORD` | MySQL 密码 | 12345678 |
| `REDIS_HOST` | Redis 地址 | localhost |
| `MILVUS_HOST` | Milvus 地址 | localhost |
| `OLLAMA_BASE_URL` | Ollama 服务地址 | http://localhost:11434 |
| `OLLAMA_ENABLED` | 是否启用 Ollama | true |
| `EMBEDDING_MODEL_PATH` | Embedding 模型路径 | - |
| `RERANKER_MODEL_PATH` | Reranker 模型路径 | - |
| `SEGMENTATION_MODEL_PATH` | 语义分割模型路径 | - |
| `EMBEDDING_MODEL_DIR` | Docker 模型挂载源目录 | D:/AI-Models/Embedding |

## License

MIT
