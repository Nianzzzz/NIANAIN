"""
GitHub/网页 Markdown 抓取器
使用 requests + BeautifulSoup 抓取技术文档
"""
import os
import sys
import re
import time
import hashlib
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime

import requests
from bs4 import BeautifulSoup


# 默认配置：目标URL列表
# 用户可以修改这个列表添加更多源
DEFAULT_TARGETS = [
    # LLM/RAG 相关教程
    {
        "url": "https://raw.githubusercontent.com/mlabonne/llm-course/main/README.md",
        "filename": "llm_course_overview.md",
        "description": "LLM课程 - 大模型学习路线图"
    },
    {
        "url": "https://raw.githubusercontent.com/patchy631/ai-engineering-hub/main/README.md",
        "filename": "ai_engineering_hub.md",
        "description": "AI工程中心 - 实践项目合集"
    },
    # LangChain 文档
    {
        "url": "https://raw.githubusercontent.com/langchain-ai/langchain/master/README.md",
        "filename": "langchain_readme.md",
        "description": "LangChain官方README"
    },
    # RAG相关
    {
        "url": "https://raw.githubusercontent.com/ray-project/llm-applications/main/README.md",
        "filename": "rag_best_practices.md",
        "description": "RAG最佳实践指南"
    },
    # 向量数据库
    {
        "url": "https://raw.githubusercontent.com/milvus-io/milvus/master/README.md",
        "filename": "milvus_readme.md",
        "description": "Milvus向量数据库介绍"
    },
    # 面试题集合
    {
        "url": "https://raw.githubusercontent.com/WeastLifang/GPT-4o-Interview-Questions/main/README.md",
        "filename": "llm_interview_questions.md",
        "description": "大模型面试题汇总"
    },
    # 中文资源
    {
        "url": "https://raw.githubusercontent.com/liguodongiot/llm-resource/main/README.md",
        "filename": "llm_resources_cn.md",
        "description": "中文LLM资源汇总"
    },
]


def clean_filename(url: str, custom_name: str = None) -> str:
    """
    从URL生成安全的文件名

    Args:
        url: 原始URL
        custom_name: 自定义文件名

    Returns:
        安全的文件名
    """
    if custom_name:
        return custom_name

    # 从URL路径提取文件名
    parsed = urlparse(url)
    path = parsed.path

    # 获取最后一部分作为文件名
    filename = Path(path).name

    # 如果没有文件名，使用域名+路径哈希
    if not filename or filename == '/':
        url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
        filename = f"fetched_{url_hash}.md"

    # 确保有.md后缀
    if not filename.endswith('.md'):
        filename += '.md'

    # 清理不安全字符
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)

    return filename


def fetch_raw_content(url: str, timeout: int = 30) -> tuple:
    """
    获取URL的原始内容

    Args:
        url: 目标URL
        timeout: 超时时间

    Returns:
        (成功标志, 内容或错误信息)
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0'
    }

    try:
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()

        # 检测编码
        if response.encoding == 'ISO-8859-1':
            response.encoding = response.apparent_encoding

        return True, response.text

    except requests.exceptions.Timeout:
        return False, f"请求超时 ({timeout}s)"
    except requests.exceptions.ConnectionError:
        return False, "连接错误"
    except requests.exceptions.HTTPError as e:
        return False, f"HTTP错误: {e.response.status_code}"
    except Exception as e:
        return False, f"请求异常: {str(e)}"


def fetch_github_repo_readme(repo_url: str) -> tuple:
    """
    从GitHub仓库URL获取README的raw内容

    Args:
        repo_url: GitHub仓库URL，如 https://github.com/user/repo

    Returns:
        (成功标志, 内容或错误信息)
    """
    # 转换URL为raw格式
    # https://github.com/user/repo -> https://raw.githubusercontent.com/user/repo/main/README.md

    parsed = urlparse(repo_url)

    if parsed.netloc != 'github.com':
        return False, "不是GitHub URL"

    path_parts = parsed.path.strip('/').split('/')
    if len(path_parts) < 2:
        return False, "无效的GitHub仓库URL"

    user, repo = path_parts[0], path_parts[1]

    # 尝试多个可能的README路径
    possible_paths = [
        f"main/README.md",
        f"master/README.md",
        f"main/readme.md",
        f"master/readme.md",
    ]

    for path in possible_paths:
        raw_url = f"https://raw.githubusercontent.com/{user}/{repo}/{path}"
        success, content = fetch_raw_content(raw_url)
        if success:
            return True, content

    return False, "无法获取README文件"


def scrape_webpage(url: str) -> tuple:
    """
    抓取普通网页内容，提取正文

    Args:
        url: 网页URL

    Returns:
        (成功标志, 内容或错误信息)
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.0'
    }

    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # 移除脚本和样式
        for script in soup(['script', 'style', 'nav', 'footer', 'header']):
            script.decompose()

        # 尝试找到主要内容区域
        main_content = None

        # 常见的正文容器选择器
        selectors = [
            'article',
            'main',
            '.content',
            '.post-content',
            '.entry-content',
            '#content',
            '.documentation',
            '.markdown-body',
        ]

        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                main_content = element
                break

        # 如果没找到，使用body
        if not main_content:
            main_content = soup.find('body')

        if main_content:
            # 提取文本
            text = main_content.get_text(separator='\n', strip=True)

            # 清理多余空行
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            text = '\n\n'.join(lines)

            # 转换为Markdown格式
            title = soup.title.string if soup.title else "Fetched Content"
            markdown_content = f"# {title}\n\nSource: {url}\n\n{text}"

            return True, markdown_content

        return False, "无法提取页面内容"

    except Exception as e:
        return False, f"抓取失败: {str(e)}"


def save_content(content: str, output_path: Path, metadata: dict = None) -> bool:
    """
    保存内容到文件

    Args:
        content: 要保存的内容
        output_path: 输出路径
        metadata: 元数据信息

    Returns:
        是否成功
    """
    try:
        # 添加文件头信息
        header = f"""---
fetch_time: {datetime.now().isoformat()}
source: {metadata.get('source', 'unknown')}
description: {metadata.get('description', '')}
---

""" if metadata else ""

        full_content = header + content

        output_path.write_text(full_content, encoding='utf-8')
        return True

    except Exception as e:
        print(f"    保存失败: {e}")
        return False


def process_target(target: dict, output_dir: Path) -> bool:
    """
    处理单个目标

    Args:
        target: 包含url、filename等信息的字典
        output_dir: 输出目录

    Returns:
        是否成功
    """
    url = target.get('url')
    custom_filename = target.get('filename')
    description = target.get('description', '')

    if not url:
        print(f"  [SKIP] 缺少URL")
        return False

    # 生成文件名
    filename = clean_filename(url, custom_filename)
    output_path = output_dir / filename

    print(f"\n  [获取] {description or url}")
    print(f"  URL: {url}")

    # 检查是否已存在
    if output_path.exists():
        print(f"  [SKIP] 文件已存在: {filename}")
        return True

    # 判断URL类型并获取内容
    parsed = urlparse(url)

    if 'raw.githubusercontent.com' in url:
        # 直接获取raw内容
        success, content = fetch_raw_content(url)
    elif parsed.netloc == 'github.com':
        # GitHub仓库，获取README
        success, content = fetch_github_repo_readme(url)
    elif url.endswith('.md'):
        # Markdown文件直接获取
        success, content = fetch_raw_content(url)
    else:
        # 普通网页，需要抓取
        success, content = scrape_webpage(url)

    if not success:
        print(f"  [ERROR] {content}")
        return False

    # 保存内容
    metadata = {
        'source': url,
        'description': description
    }

    if save_content(content, output_path, metadata):
        size_kb = len(content) / 1024
        print(f"  [OK] 已保存: {filename} ({size_kb:.1f} KB)")
        return True
    else:
        print(f"  [ERROR] 保存失败")
        return False


def main():
    """主函数"""
    print("=" * 60)
    print("GitHub/网页 Markdown 抓取器")
    print("=" * 60)

    # 创建输出目录
    output_dir = Path("data")
    output_dir.mkdir(exist_ok=True)
    print(f"\n[输出目录] {output_dir.absolute()}")

    # 加载目标列表
    # 支持从环境变量或命令行参数加载自定义配置
    import json

    targets = DEFAULT_TARGETS

    # 检查是否有自定义配置文件
    config_file = Path("scripts/fetch_targets.json")
    if config_file.exists():
        print(f"\n[配置] 从 {config_file} 加载自定义目标")
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                custom_targets = json.load(f)
                if isinstance(custom_targets, list):
                    targets = custom_targets
                    print(f"  加载了 {len(targets)} 个自定义目标")
        except Exception as e:
            print(f"  加载失败，使用默认配置: {e}")

    print(f"\n[目标列表] 共 {len(targets)} 个")
    for i, t in enumerate(targets, 1):
        desc = t.get('description', t.get('url', 'Unknown'))
        print(f"  {i}. {desc}")

    # 开始抓取
    print(f"\n[开始抓取]\n")

    success_count = 0
    fail_count = 0

    for i, target in enumerate(targets, 1):
        print(f"[{i}/{len(targets)}]", end="")

        if process_target(target, output_dir):
            success_count += 1
        else:
            fail_count += 1

        # 短暂延迟，避免请求过快
        if i < len(targets):
            time.sleep(0.5)

    # 统计结果
    print("\n" + "=" * 60)
    print("抓取完成!")
    print("=" * 60)
    print(f"成功: {success_count} | 失败: {fail_count}")
    print(f"\n已下载的文件:")

    # 列出下载的文件
    md_files = sorted(output_dir.glob("*.md"))
    for f in md_files:
        size_kb = f.stat().st_size / 1024
        print(f"  - {f.name} ({size_kb:.1f} KB)")

    print(f"\n总计: {len(md_files)} 个Markdown文件")

    # 提示如何添加更多源
    print(f"\n[提示] 添加更多抓取目标:")
    print(f"  1. 创建 scripts/fetch_targets.json 文件")
    print(f"  2. 格式示例:")
    print(f'''     [
       {{
         "url": "https://raw.githubusercontent.com/user/repo/main/README.md",
         "filename": "custom_name.md",
         "description": "描述信息"
       }}
     ]''')

    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
