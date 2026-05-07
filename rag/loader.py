"""
文档加载与解析模块
支持多种格式文档解析，预留高级解析接口
"""
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from pathlib import Path
import os


class BaseLoader(ABC):
    """文档加载器基类"""

    @abstractmethod
    def load(self, file_path: str) -> List[Dict[str, Any]]:
        """加载文档，返回文本块列表"""
        pass


class TextLoader(BaseLoader):
    """纯文本加载器"""

    def load(self, file_path: str) -> List[Dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return [{"text": content, "source": file_path}]


class MarkdownLoader(BaseLoader):
    """Markdown 文档加载器"""

    def load(self, file_path: str) -> List[Dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return [{"text": content, "source": file_path}]


class PDFLoader(BaseLoader):
    """PDF 文档加载器"""

    def load(self, file_path: str) -> List[Dict[str, Any]]:
        from pypdf import PdfReader

        reader = PdfReader(file_path)
        chunks = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text.strip():
                chunks.append({
                    "text": text,
                    "source": file_path,
                    "page": i + 1
                })
        return chunks

    def extract_images(self, file_path: str, output_dir: str = None) -> List[Dict[str, Any]]:
        """从 PDF 中提取图片，返回 [{path, page, index}]"""
        from pypdf import PdfReader
        if output_dir is None:
            output_dir = str(Path(file_path).parent / "pdf_images")
        os.makedirs(output_dir, exist_ok=True)

        reader = PdfReader(file_path)
        images = []
        img_idx = 0

        for page_idx, page in enumerate(reader.pages):
            resources = page.get("/Resources")
            if not resources or "/XObject" not in resources:
                continue
            x_objects = resources["/XObject"].get_object()
            for obj_name in x_objects:
                obj = x_objects[obj_name].get_object()
                if obj.get("/Subtype") == "/Image":
                    try:
                        from PIL import Image
                        size = (obj["/Width"], obj["/Height"])
                        data = obj.get_data()
                        cs = obj.get("/ColorSpace", "/DeviceRGB")
                        if isinstance(cs, list):
                            cs = cs[0]
                        mode = {"DeviceRGB": "RGB", "DeviceCMYK": "CMYK", "DeviceGray": "L"}.get(str(cs), "RGB")
                        img = Image.frombytes(mode, size, data)
                        if mode == "CMYK":
                            img = img.convert("RGB")
                        img_path = os.path.join(output_dir, f"page{page_idx+1}_img{img_idx}.png")
                        img.save(img_path)
                        images.append({"path": img_path, "page": page_idx + 1, "index": img_idx})
                        img_idx += 1
                    except Exception:
                        pass
        return images


class DocxLoader(BaseLoader):
    """Word 文档加载器"""

    def load(self, file_path: str) -> List[Dict[str, Any]]:
        from docx import Document

        doc = Document(file_path)
        chunks = []
        current_text = []
        current_heading = None

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            # 检测标题
            if para.style.name.startswith("Heading"):
                # 保存前一段落
                if current_text:
                    chunks.append({
                        "text": "\n".join(current_text),
                        "source": file_path,
                        "heading": current_heading
                    })
                    current_text = []
                current_heading = text
            else:
                current_text.append(text)

        # 保存最后一段
        if current_text:
            chunks.append({
                "text": "\n".join(current_text),
                "source": file_path,
                "heading": current_heading
            })

        return chunks


class PPTLoader(BaseLoader):
    """PPT 文档加载器（预留递归解析接口）"""

    def load(self, file_path: str) -> List[Dict[str, Any]]:
        from pptx import Presentation

        prs = Presentation(file_path)
        chunks = []

        for i, slide in enumerate(prs.slides):
            slide_text = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_text.append(shape.text.strip())

            if slide_text:
                chunks.append({
                    "text": "\n".join(slide_text),
                    "source": file_path,
                    "slide": i + 1
                })

        return chunks


class HTMLLoader(BaseLoader):
    """HTML 网页加载器"""

    def load(self, file_path: str) -> List[Dict[str, Any]]:
        from bs4 import BeautifulSoup

        with open(file_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")

        # 提取正文
        for script in soup(["script", "style"]):
            script.decompose()

        text = soup.get_text(separator="\n")
        lines = [line.strip() for line in text.split("\n") if line.strip()]

        return [{"text": "\n".join(lines), "source": file_path}]


class AdvancedLoader(ABC):
    """
    高级文档解析接口（预留）
    支持 OCR 提取、XPath 结构化解析、PPT 递归解析等
    """

    @staticmethod
    def glm_ocr_parse(file_path: str) -> Dict[str, Any]:
        """
        GLM-OCR 多模态文档解析（占位接口）

        此方法为后续接入 GLM-OCR 模型预留。
        GLM-OCR 是基于 GLM 的视觉语言模型，可对 PDF、图片等
        复杂文档进行版面分析、表格识别、公式识别等。

        支持场景：
        - 扫描版 PDF 文字提取
        - 图片中的文字识别（OCR）
        - 表格结构化解析
        - 图表内容理解
        - 公式识别（LaTeX 输出）

        使用方式（后续实现）：
        ```python
        from zhipuai import ZhipuAI

        client = ZhipuAI(api_key="your-api-key")
        response = client.chat.completions.create(
            model="glm-ocr-pro",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": file_path}},
                    {"type": "text", "text": "请识别图片中的所有文字并以 Markdown 格式输出"}
                ]
            }]
        )
        return response.choices[0].message.content
        ```

        Args:
            file_path: 文档路径（支持 PDF、图片等）

        Returns:
            解析结果字典，包含 text（识别的文本）、tables（表格列表）、 formulas（公式列表）等

        Raises:
            NotImplementedError: 当前版本为占位实现，需配置 GLM-OCR API
        """
        # TODO: 后续接入本地 GLM-OCR 模型或 API
        # 本地部署方案可考虑：
        # 1. QAnything 部署的 OCR 服务
        # 2. PaddleOCR + 自建服务
        # 3. 第三方 OCR API（如阿里云、腾讯云）
        raise NotImplementedError(
            "GLM-OCR 解析需配置 OCR 引擎。"
            "当前仅支持基础文本提取，如需解析扫描版 PDF 或图片，"
            "请先配置 GLM-OCR、QAnything 或 PaddleOCR 等 OCR 服务。"
        )

    @staticmethod
    def ocr_extract(image_path: str) -> str:
        """OCR 文字识别提取"""
        # 预留接口：可接入 EasyOCR、PaddleOCR 等
        # 优先尝试调用 glm_ocr_parse
        try:
            result = AdvancedLoader.glm_ocr_parse(image_path)
            return result.get("text", "")
        except NotImplementedError:
            pass

        # 兜底方案：使用简单 OCR
        raise NotImplementedError("OCR 提取需配置 OCR 引擎")

    @staticmethod
    def xpath_parse(html_content: str, xpath: str) -> List[str]:
        """XPath 结构化解析"""
        # 预留接口：可使用 lxml 解析
        raise NotImplementedError("XPath 解析需配置解析器")

    @staticmethod
    def recursive_ppt_parse(ppt_path: str, depth: int = 0) -> List[Dict[str, Any]]:
        """PPT 递归解析（提取嵌套内容）"""
        # 预留接口：递归解析 PPT 中的图表、嵌入对象等
        raise NotImplementedError("递归 PPT 解析需配置解析器")


class DocumentLoader:
    """统一文档加载入口"""

    LOADERS = {
        ".txt": TextLoader,
        ".md": MarkdownLoader,
        ".pdf": PDFLoader,
        ".docx": DocxLoader,
        ".doc": DocxLoader,
        ".pptx": PPTLoader,
        ".ppt": PPTLoader,
        ".html": HTMLLoader,
        ".htm": HTMLLoader,
    }

    @classmethod
    def load(cls, file_path: str) -> List[Dict[str, Any]]:
        """根据文件类型自动选择加载器"""
        ext = Path(file_path).suffix.lower()

        loader_cls = cls.LOADERS.get(ext)
        if loader_cls is None:
            raise ValueError(f"不支持的文件类型: {ext}")

        loader = loader_cls()
        return loader.load(file_path)

    @classmethod
    def load_directory(cls, directory: str, extensions: List[str] = None) -> List[Dict[str, Any]]:
        """批量加载目录下的文档"""
        if extensions is None:
            extensions = list(cls.LOADERS.keys())

        all_chunks = []
        for ext in extensions:
            for file_path in Path(directory).rglob(f"*{ext}"):
                try:
                    chunks = cls.load(str(file_path))
                    all_chunks.extend(chunks)
                except Exception as e:
                    print(f"[Loader] 加载失败 {file_path}: {e}")

        return all_chunks