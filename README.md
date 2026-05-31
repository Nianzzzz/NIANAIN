# NIANAIN - AI 大模型学习与面试准备 RAG 知识库系统

私有化部署的 AI 学习平台，支持多云端大模型 + 本地模型，具备完整 RAG 检索、知识库管理、联网搜索等能力。

## 功能特性

### 对话与模型
- **多厂商模型管理**：支持 9+ 厂商（阿里云百炼、DeepSeek、OpenAI、SiliconFlow、智谱、月之暗面、NVIDIA NIM、Ollama、自定义）
- **7 种模型类型**：对话、向量、多模态、重排序、语音、图片生成、编码模型独立配置
- **流式逐字输出**：SSE 实时流式返回，支持中途停止生成
- **实时 Markdown 渲染**：代码高亮、数学公式（KaTeX）、思考过程折叠展示
- **对话上下文记忆**：多轮对话自动携带历史上下文
- **学习建议**：回答完成后自动生成后续学习建议

### 知识库（RAG）
- **文档入库向导**：引导式操作，支持 .md .txt .pdf .docx
- **多切块策略**：通用切块、Markdown 感知、问答对、论文模式、表格模式、语义切块
- **父子分块**：子块用于向量检索，父块作为 LLM 上下文
- **三级防线检索**：Redis 缓存 → MySQL FAQ → Milvus 混合向量检索
- **混合召回**：稠密 + 稀疏向量召回 + Reranker 精排
- **HyDE 改写**：假设性文档嵌入提升检索质量
- **Embedding 模型一致性**：切块和检索使用相同模型，确保语义空间一致
- **多模态支持**：PDF 图片提取 + VL 模型分析（可选）

### 联网搜索
- **Tavily 搜索**：配置 API Key 后一键开启联网搜索
- **来源标注**：搜索结果以序号引用，区分知识库检索与联网搜索

### 其他
- **笔记系统**：Markdown 笔记编辑，支持导入知识库
- **用户认证**：JWT Token 鉴权，支持注册/登录
- **主题个性化**：深色/浅色/跟随系统、字体大小调节
- **设置持久化**：用户的每一个选择和设置都持久化保存

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + Vite + Tailwind CSS + Lucide Icons |
| 后端 | FastAPI + SQLAlchemy + Pydantic |
| 向量库 | Milvus 2.4 |
| 缓存 | Redis 7.2 |
| 数据库 | MySQL 8.0 |
| 文件存储 | MinIO |
| Embedding | 远程 API（DashScope/OpenAI/SiliconFlow 等）/ 本地 BGE-M3 |
| Reranker | BGE-Reranker-Large（本地）|
| LLM | OpenAI 兼容接口（阿里云/DeepSeek/NVIDIA/Ollama 等）|

## 快速开始

### 环境要求
- Docker & Docker Compose
- 8GB+ 内存（Milvus 需要较多内存）
- （可选）NVIDIA GPU — 用于本地 Embedding/Reranker 加速

### 一键部署

```bash
# 1. 克隆项目
git clone https://gitee.com/Nianzzzz/nianain.git
cd nianain

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 API Key 和数据库密码

# 3. 启动所有服务
cd docker
docker compose up -d

# 4. 访问
# 前端：http://localhost:3000
# 后端 API：http://localhost:8001
```

### 本地开发

```bash
# 后端
pip install -r requirements.txt
python main.py

# 前端
cd frontend
npm install
npm run dev
```

## 项目结构

```
├── api/                  # FastAPI 路由
│   ├── routes.py         # 主路由（问答、模型、厂商管理）
│   ├── kb_routes.py      # 知识库路由（文档上传、切块、入库）
│   ├── note_routes.py    # 笔记路由
│   └── auth.py           # JWT 认证
├── core/
│   └── config.py         # 全局配置
├── database/             # 数据库客户端
│   ├── milvus_client.py  # Milvus 向量库
│   ├── mysql_client.py   # MySQL
│   ├── redis_client.py   # Redis 缓存
│   └── models.py         # SQLAlchemy 模型
├── rag/                  # RAG 核心模块
│   ├── chunker.py        # 文档切块（6种策略 + 父子分块）
│   ├── retriever.py      # 混合检索（稠密+稀疏+Rerank）
│   ├── llm_factory.py    # 多厂商 LLM 调用
│   ├── loader.py         # 文档加载（PDF/DOCX/PPTX/MD/TXT）
│   ├── router.py         # 意图路由
│   ├── generator.py      # 答案生成
│   └── web_search.py     # Tavily 联网搜索
├── frontend/             # Vue 3 前端
│   └── src/
│       ├── components/   # Vue 组件
│       ├── api.js        # API 调用层
│       └── App.vue       # 主应用
├── docker/               # Docker 部署配置
├── conf/                 # LLM 厂商配置
├── scripts/              # 工具脚本
├── main.py               # 应用入口
├── requirements.txt      # Python 依赖
└── .env.example          # 环境变量示例
```

## 环境变量

参考 `.env.example` 配置：

| 变量 | 说明 |
|------|------|
| `MYSQL_ROOT_PASSWORD` | MySQL 密码 |
| `JWT_SECRET` | JWT 签名密钥 |
| `DASHSCOPE_API_KEY` | 阿里云百炼 API Key |
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `NVIDIA_API_KEY` | NVIDIA NIM API Key |
| `TAVILY_API_KEY` | Tavily 搜索 API Key |

> 也可在运行时通过前端「设置 → 模型厂商管理」动态配置 API Key。

## 使用说明

### 首次使用

1. 访问 `http://localhost:3000` 注册账号
2. 进入「设置 → 模型厂商管理」配置 API Key
3. 在「默认模型」中选择各类任务的默认模型
4. 打开右侧知识库面板，上传文档并选择 Embedding 模型
5. 开启知识库开关，开始问答

### 知识库使用

- 上传文档时选择 Embedding 模型（如 text-embedding-v3）
- 在「检索模型设置」中选择与切块一致的 Embedding 模型
- 文档列表会显示每个文档使用的 Embedding 模型
- 检索无结果时会提示切换 Embedding 模型

### 多模型管理

- 支持同时配置多个厂商的 API Key
- 每种模型类型（对话/向量/多模态等）独立选择
- 对话时可随时切换模型

## License

MIT
