"""
HTML 文档处理器
使用 BeautifulSoup 处理 HTML 文档，提取文本、表格等内容
"""

import logging
from pathlib import Path
from typing import Any, List

try:
    from bs4 import BeautifulSoup, Tag
except ImportError:
    BeautifulSoup = None
    Tag = None

from ..document_processor import (
    DocumentProcessor,
    DocumentResult,
    FormulaData,
    ImageData,
    ProcessingFailedError,
    TableData,
    TextChunk,
)

logger = logging.getLogger(__name__)


class HTMLProcessor(DocumentProcessor):
    """HTML 文档处理器，使用 BeautifulSoup 处理 HTML 文档"""

    supported_extensions = [".html", ".htm"]

    def __init__(self):
        if BeautifulSoup is None:
            logger.warning("beautifulsoup4 未安装，HTML 处理功能不可用")
            self.available = False
        else:
            self.available = True

    def can_process(self, file_path: str) -> bool:
        """检查是否可以处理指定文件类型"""
        if not self.available:
            return False

        file_extension = Path(file_path).suffix.lower()
        return file_extension in self.supported_extensions

    def process_document(self, file_path: str) -> DocumentResult:
        """处理 HTML 文档并提取所有内容"""
        if not self.available:
            raise ProcessingFailedError("beautifulsoup4 未安装，无法处理 HTML 文件")

        try:
            logger.info(f"开始处理 HTML 文档: {file_path}")

            # 读取 HTML 文件
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                html_content = f.read()

            # 解析 HTML
            soup = BeautifulSoup(html_content, "html.parser")

            # 提取各种内容
            text_chunks = self.extract_text_chunks(soup)
            images = self.extract_images(soup)
            tables = self.extract_tables(soup)
            formulas = self.extract_formulas(soup)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=1,  # HTML 文件视为单页
                processing_status="completed",
            )

            logger.info(
                f"成功处理 HTML 文档，提取了 {len(text_chunks)} 个文本块，"
                f"{len(images)} 个图片引用，{len(tables)} 个表格，{len(formulas)} 个公式"
            )
            return result

        except Exception as e:
            logger.error(f"处理 HTML 文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"HTML 处理失败: {e}")

    def extract_text_chunks(self, soup: Any) -> List[TextChunk]:
        """从 HTML 文档中提取文本块"""
        chunks = []
        paragraph_index = 0

        # 移除脚本和样式标签
        for script in soup(["script", "style"]):
            script.decompose()

        # 按语义标签提取文本
        text_tags = [
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",  # 标题
            "p",  # 段落
            "div",  # 通用容器
            "article",
            "section",  # 语义容器
            "blockquote",  # 引用
            "li",  # 列表项
            "td",
            "th",  # 表格单元格（如果不在表格处理中）
        ]

        for tag_name in text_tags:
            elements = soup.find_all(tag_name)

            for element in elements:
                # 跳过嵌套在表格中的元素（避免重复处理）
                if tag_name in ["td", "th"] and element.find_parent("table"):
                    continue

                text = element.get_text(strip=True)
                if text:  # 跳过空文本
                    # 添加标签信息作为上下文
                    tag_info = self._get_tag_context(element, tag_name)

                    # 如果文本很长，分割成较小的块
                    if len(text) > 1000:
                        sub_chunks = self._split_long_text(text, 800)
                        for j, sub_text in enumerate(sub_chunks):
                            chunk = TextChunk(
                                content=f"{tag_info}{sub_text}",
                                page_number=1,
                                paragraph_index=paragraph_index,
                                position_x=0.0,
                                position_y=float(paragraph_index * 20 + j * 5),
                            )
                            chunks.append(chunk)
                    else:
                        chunk = TextChunk(
                            content=f"{tag_info}{text}",
                            page_number=1,
                            paragraph_index=paragraph_index,
                            position_x=0.0,
                            position_y=float(paragraph_index * 20),
                        )
                        chunks.append(chunk)

                    paragraph_index += 1

        return chunks

    def _get_tag_context(self, element: Any, tag_name: str) -> str:
        """获取标签的上下文信息"""
        context = ""

        # 标题标签
        if tag_name.startswith("h"):
            level = tag_name[1]
            context = f"[{level}级标题] "
        elif tag_name == "blockquote":
            context = "[引用] "
        elif tag_name == "li":
            context = "[列表项] "
        elif tag_name in ["article", "section"]:
            context = f"[{tag_name}] "

        # 检查类名和ID
        if element.get("class"):
            class_names = " ".join(element.get("class"))
            context += f"[类: {class_names}] "

        if element.get("id"):
            context += f"[ID: {element.get('id')}] "

        return context

    def _split_long_text(self, text: str, max_length: int) -> List[str]:
        """将长文本分割成较小的块"""
        chunks = []
        sentences = text.split("。")  # 按句号分割

        current_chunk = ""
        for sentence in sentences:
            if len(current_chunk + sentence + "。") <= max_length:
                current_chunk += sentence + "。"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence + "。"

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks if chunks else [text]

    def extract_images(self, soup: Any) -> List[ImageData]:
        """从 HTML 文档中提取图片信息"""
        images = []

        # 查找所有图片标签
        img_tags = soup.find_all("img")

        for i, img in enumerate(img_tags):
            try:
                src = img.get("src", "")
                alt = img.get("alt", "")
                title = img.get("title", "")

                # 构建图片描述
                description = ""
                if alt:
                    description += f"Alt: {alt}"
                if title:
                    description += (
                        f" Title: {title}" if description else f"Title: {title}"
                    )
                if not description:
                    description = "图片"

                image_data = ImageData(
                    image_path=src,  # 这里是图片的URL或路径
                    page_number=1,
                    position_x=0.0,
                    position_y=float(i * 100),
                    width=float(img.get("width", 0)) if img.get("width") else 0.0,
                    height=float(img.get("height", 0)) if img.get("height") else 0.0,
                    ocr_text=description,  # 使用alt和title作为图片描述
                )
                images.append(image_data)

            except Exception as e:
                logger.warning(f"处理图片标签失败 (索引 {i}): {e}")
                continue

        return images

    def extract_tables(self, soup: Any) -> List[TableData]:
        """从 HTML 文档中提取表格"""
        tables = []

        # 查找所有表格
        table_tags = soup.find_all("table")

        for i, table in enumerate(table_tags):
            try:
                # 提取表格数据
                table_data = []
                headers = []

                # 处理表头
                thead = table.find("thead")
                if thead:
                    header_rows = thead.find_all("tr")
                    for row in header_rows:
                        header_cells = row.find_all(["th", "td"])
                        row_headers = [
                            cell.get_text(strip=True) for cell in header_cells
                        ]
                        if row_headers:
                            headers.extend(row_headers)
                            break  # 只取第一行作为表头

                # 处理表体
                tbody = table.find("tbody") or table
                rows = tbody.find_all("tr")

                for row in rows:
                    # 跳过表头行（如果在tbody中）
                    if thead is None and not table_data and not headers:
                        # 第一行可能是表头
                        header_cells = row.find_all(["th", "td"])
                        potential_headers = [
                            cell.get_text(strip=True) for cell in header_cells
                        ]
                        # 如果第一行包含th标签或看起来像表头，将其作为表头
                        if row.find("th") or self._looks_like_header(potential_headers):
                            headers = potential_headers
                            continue

                    cells = row.find_all(["td", "th"])
                    row_data = []

                    for cell in cells:
                        cell_text = cell.get_text(strip=True)

                        # 处理合并单元格
                        cell_info = {
                            "text": cell_text,
                            "colspan": int(cell.get("colspan", 1)),
                            "rowspan": int(cell.get("rowspan", 1)),
                        }
                        row_data.append(cell_info)

                    if row_data:
                        table_data.append(row_data)

                if table_data:
                    # 创建结构化表格数据
                    structured_data = {
                        "headers": headers,
                        "rows": table_data,
                        "row_count": len(table_data),
                        "col_count": len(table_data[0]) if table_data else 0,
                        "caption": (
                            table.find("caption").get_text(strip=True)
                            if table.find("caption")
                            else ""
                        ),
                    }

                    # 生成表格的文本表示
                    table_text = self._format_table_as_text(structured_data)

                    # 生成表格描述
                    description = self._generate_table_description(structured_data)

                    table_obj = TableData(
                        page_number=1,
                        position_x=0.0,
                        position_y=float(i * 150),
                        table_data=structured_data,
                        table_text=f"{description}\n\n{table_text}",
                    )
                    tables.append(table_obj)

            except Exception as e:
                logger.warning(f"提取表格失败 (表格 {i}): {e}")
                continue

        return tables

    def _looks_like_header(self, row_data: List[str]) -> bool:
        """判断一行数据是否看起来像表头"""
        if not row_data:
            return False

        # 简单的启发式规则
        # 如果大部分单元格都不是纯数字，可能是表头
        non_numeric_count = sum(
            1
            for cell in row_data
            if not cell.replace(".", "").replace(",", "").isdigit()
        )
        return non_numeric_count > len(row_data) / 2

    def _format_table_as_text(self, structured_data: dict) -> str:
        """将结构化表格数据格式化为文本"""
        text_lines = []

        # 添加标题
        if structured_data.get("caption"):
            text_lines.append(f"表格标题: {structured_data['caption']}")
            text_lines.append("")

        # 添加表头
        if structured_data["headers"]:
            header_line = " | ".join(structured_data["headers"])
            text_lines.append(header_line)
            text_lines.append("-" * len(header_line))

        # 添加数据行
        for row in structured_data["rows"]:
            row_texts = []
            for cell in row:
                if isinstance(cell, dict):
                    text = cell["text"]
                    # 处理合并单元格
                    if cell.get("colspan", 1) > 1:
                        text += f" (跨{cell['colspan']}列)"
                    if cell.get("rowspan", 1) > 1:
                        text += f" (跨{cell['rowspan']}行)"
                    row_texts.append(text)
                else:
                    row_texts.append(str(cell))
            text_lines.append(" | ".join(row_texts))

        return "\n".join(text_lines)

    def _generate_table_description(self, structured_data: dict) -> str:
        """生成表格的描述信息"""
        row_count = structured_data["row_count"]
        col_count = structured_data["col_count"]

        description = f"HTML表格包含 {row_count} 行 {col_count} 列"

        if structured_data.get("caption"):
            description += f"，标题：{structured_data['caption']}"

        if structured_data["headers"]:
            headers_text = "、".join(structured_data["headers"][:3])  # 只显示前3个表头
            if len(structured_data["headers"]) > 3:
                headers_text += "等"
            description += f"，表头包括：{headers_text}"

        return description

    def extract_formulas(self, soup: Any) -> List[FormulaData]:
        """从 HTML 文档中提取数学公式"""
        formulas = []
        formula_index = 0

        # 查找 MathML 公式
        math_elements = soup.find_all("math")
        for math in math_elements:
            try:
                # 提取 MathML 内容
                mathml_content = str(math)
                text_content = math.get_text(strip=True)

                formula_data = FormulaData(
                    page_number=1,
                    position_x=0.0,
                    position_y=float(formula_index * 50),
                    latex_content=mathml_content,  # 存储 MathML
                    text_description=f"MathML公式: {text_content}",
                )
                formulas.append(formula_data)
                formula_index += 1

            except Exception as e:
                logger.warning(f"处理 MathML 公式失败: {e}")
                continue

        # 查找 LaTeX 公式（常见的分隔符）
        latex_patterns = [
            (r"\$\$", r"\$\$"),  # 块级公式
            (r"\$", r"\$"),  # 行内公式
            (r"\[", r"\]"),  # 块级公式
            (r"\(", r"\)"),  # 行内公式
        ]

        # 获取页面的纯文本内容
        page_text = soup.get_text()

        for start_delim, end_delim in latex_patterns:
            import re

            pattern = re.escape(start_delim) + r"(.*?)" + re.escape(end_delim)
            matches = re.findall(pattern, page_text, re.DOTALL)

            for match in matches:
                if match.strip():
                    formula_data = FormulaData(
                        page_number=1,
                        position_x=0.0,
                        position_y=float(formula_index * 50),
                        latex_content=match.strip(),
                        text_description=f"LaTeX公式: {match.strip()[:50]}...",
                    )
                    formulas.append(formula_data)
                    formula_index += 1

        # 查找包含数学符号的元素
        math_classes = ["math", "formula", "equation", "latex"]
        for class_name in math_classes:
            elements = soup.find_all(class_=class_name)
            for element in elements:
                text = element.get_text(strip=True)
                if text and self._contains_math_expression(text):
                    formula_data = FormulaData(
                        page_number=1,
                        position_x=0.0,
                        position_y=float(formula_index * 50),
                        latex_content=text,
                        text_description=f"数学表达式: {text}",
                    )
                    formulas.append(formula_data)
                    formula_index += 1

        return formulas

    def _contains_math_expression(self, text: str) -> bool:
        """检查文本是否包含数学表达式"""
        # 数学符号和函数
        math_indicators = [
            "=",
            "+",
            "-",
            "×",
            "÷",
            "^",
            "√",
            "∑",
            "∫",
            "∂",
            "∞",
            "sin",
            "cos",
            "tan",
            "log",
            "ln",
            "exp",
            "lim",
            "α",
            "β",
            "γ",
            "δ",
            "π",
            "θ",
            "λ",
            "μ",
            "σ",
            "Σ",
            "Π",
            "≤",
            "≥",
            "≠",
            "≈",
            "∈",
            "∉",
            "⊂",
            "⊃",
            "∪",
            "∩",
        ]

        text_lower = text.lower()

        # 检查是否包含数学符号或函数
        has_math_symbol = any(symbol in text for symbol in math_indicators)

        # 检查是否包含数字和运算符的组合
        has_number_operation = any(
            op in text for op in ["=", "+", "-", "×", "÷"]
        ) and any(c.isdigit() for c in text)

        return has_math_symbol or has_number_operation
