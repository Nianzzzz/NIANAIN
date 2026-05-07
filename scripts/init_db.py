"""
数据库初始化脚本
创建表结构并插入测试数据
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.mysql_client import get_mysql_client
from database.models import (
    User, UserRole, LearningModule, ModuleStatus, ModuleDifficulty,
    KnowledgeBase, FAQ
)
from sqlalchemy.orm import Session


def init_database():
    """初始化数据库"""
    print("=" * 50)
    print("NIANAIN 数据库初始化")
    print("=" * 50)

    # 获取客户端并创建表
    client = get_mysql_client()
    client.create_tables()

    # 获取会话
    session = client.get_session()

    try:
        # 检查是否已有数据
        existing_users = session.query(User).count()
        if existing_users > 0:
            print(f"\n数据库已有 {existing_users} 个用户，跳过初始化")
            return

        print("\n插入测试数据...")

        # 1. 创建管理员用户
        import secrets, hashlib
        def _make_password(pwd):
            salt = secrets.token_hex(16)
            h = hashlib.sha256(f"{pwd}{salt}".encode()).hexdigest()
            return f"{salt}${h}"

        admin = User(
            username="admin",
            email="admin@nianain.com",
            password_hash=_make_password("admin"),
            nickname="管理员",
            role=UserRole.ADMIN,
            is_active=True
        )
        session.add(admin)
        session.flush()
        print(f"  [OK] 创建管理员用户: {admin.username}")

        # 2. 创建测试学员
        student = User(
            username="student01",
            email="student@nianain.com",
            password_hash=_make_password("student01"),
            nickname="学习达人",
            role=UserRole.STUDENT,
            is_active=True
        )
        session.add(student)
        session.flush()
        print(f"  [OK] 创建学员用户: {student.username}")

        # 3. 创建学习模块
        modules_data = [
            {
                "title": "AI大模型基础入门",
                "description": "了解大语言模型的基本概念、发展历程和应用场景",
                "category": "LLM基础",
                "difficulty": ModuleDifficulty.BEGINNER,
                "order_index": 1,
                "estimated_duration": 120,
                "content_data": {
                    "sections": [
                        {"title": "什么是大语言模型", "duration": 30},
                        {"title": "Transformer架构详解", "duration": 45},
                        {"title": "主流模型对比", "duration": 45}
                    ]
                }
            },
            {
                "title": "Prompt Engineering 技巧",
                "description": "掌握提示词工程的核心技巧，提升AI交互效率",
                "category": "Prompt工程",
                "difficulty": ModuleDifficulty.BEGINNER,
                "order_index": 2,
                "estimated_duration": 90,
                "content_data": {
                    "sections": [
                        {"title": "Prompt基础结构", "duration": 20},
                        {"title": "Few-shot与Chain-of-Thought", "duration": 35},
                        {"title": "实际案例分析", "duration": 35}
                    ]
                }
            },
            {
                "title": "RAG技术实战",
                "description": "从零构建检索增强生成系统，实现知识库问答",
                "category": "RAG技术",
                "difficulty": ModuleDifficulty.INTERMEDIATE,
                "order_index": 3,
                "estimated_duration": 180,
                "prerequisites": [1],
                "content_data": {
                    "sections": [
                        {"title": "RAG架构设计", "duration": 40},
                        {"title": "向量数据库选型", "duration": 50},
                        {"title": "检索与重排序策略", "duration": 50},
                        {"title": "完整项目实战", "duration": 40}
                    ]
                }
            },
            {
                "title": "LangChain框架深度应用",
                "description": "掌握LangChain核心组件，构建复杂AI应用",
                "category": "AI框架",
                "difficulty": ModuleDifficulty.INTERMEDIATE,
                "order_index": 4,
                "estimated_duration": 150,
                "prerequisites": [1, 2],
                "content_data": {
                    "sections": [
                        {"title": "Chains与Agents", "duration": 60},
                        {"title": "Memory管理", "duration": 45},
                        {"title": "Tools集成", "duration": 45}
                    ]
                }
            },
            {
                "title": "大模型微调与部署",
                "description": "学习模型微调技术和私有化部署方案",
                "category": "模型部署",
                "difficulty": ModuleDifficulty.ADVANCED,
                "order_index": 5,
                "estimated_duration": 240,
                "prerequisites": [1, 3],
                "content_data": {
                    "sections": [
                        {"title": "微调理论基础", "duration": 60},
                        {"title": "LoRA与QLoRA实战", "duration": 90},
                        {"title": "模型量化与部署", "duration": 90}
                    ]
                }
            }
        ]

        modules = []
        for data in modules_data:
            module = LearningModule(
                **data,
                status=ModuleStatus.PUBLISHED,
                created_by=admin.id
            )
            session.add(module)
            modules.append(module)

        session.flush()
        print(f"  [OK] 创建 {len(modules)} 个学习模块")

        # 4. 创建知识库
        kb = KnowledgeBase(
            name="AI技术知识库",
            description="包含AI大模型、RAG、LangChain等技术文档",
            milvus_collection="nianain_kb_chunks",
            config={
                "embedding_model": "BAAI/bge-m3",
                "chunk_size": 512,
                "chunk_overlap": 50
            },
            created_by=admin.id
        )
        session.add(kb)
        session.flush()
        print(f"  [OK] 创建知识库: {kb.name}")

        # 5. 创建FAQ
        faqs_data = [
            {
                "question": "什么是NIANAIN？",
                "answer": "NIANAIN是一个私有化部署的AI学习与开发平台，提供结构化的AI技术学习路径和智能问答助手。",
                "category": "平台介绍",
                "keywords": "NIANAIN,平台,介绍,AI学习"
            },
            {
                "question": "如何开始学习？",
                "answer": "1. 注册账号并登录\n2. 在AI学院选择感兴趣的学习模块\n3. 按顺序完成课程内容\n4. 遇到问题可以随时问AI导师",
                "category": "使用指南",
                "keywords": "学习,开始,入门,指南"
            },
            {
                "question": "RAG是什么？",
                "answer": "RAG（Retrieval-Augmented Generation，检索增强生成）是一种将信息检索与文本生成结合的技术。它先从知识库中检索相关信息，再用大模型生成回答，有效减少幻觉问题。",
                "category": "技术概念",
                "keywords": "RAG,检索增强,生成,幻觉"
            },
            {
                "question": "支持哪些大模型？",
                "answer": "NIANAIN同时支持云端API（如Claude、GPT）和本地部署（Ollama）。你可以在设置中配置和切换不同的模型。",
                "category": "模型配置",
                "keywords": "模型,Claude,OpenAI,Ollama,本地部署"
            }
        ]

        for data in faqs_data:
            faq = FAQ(**data)
            session.add(faq)

        session.flush()
        print(f"  [OK] 创建 {len(faqs_data)} 个FAQ")

        # 提交事务
        session.commit()
        print("\n" + "=" * 50)
        print("数据库初始化完成！")
        print("=" * 50)
        print("\n测试账号:")
        print("  管理员: admin / admin@nianain.com")
        print("  学员:   student01 / student@nianain.com")
        print("\n学习模块:")
        for m in modules:
            print(f"  - {m.title} ({m.difficulty.value})")

    except Exception as e:
        session.rollback()
        print(f"\n初始化失败: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    init_database()
