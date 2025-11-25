"""
Markdown 文档处理器
使用 markdown 库处理 Markdown 文档，提取文本、表格、代码块等内容
"""

import logging
import re
from pathlib import Path
from typing import Any, List

try:
    import markdown
    from markdown.extensions import codehilite, fenced_code, tables
except ImportError:
    markdown = None
    tables = None
    codehilite = None
    fenced_code = None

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


class MarkdownProcessor(DocumentProcessor):
    """Markdown 文档处理器，使用 markdown 库处理 Markdown 文档"""

    supported_extensions = [".md", ".markdown"]

    def __init__(self):
        if markdown is None:
            logger.warning("markdown 未安装，将使用基础文本处理")
            self.available = False
        else:
            self.available = True

    def can_process(self, file_path: str) -> bool:
        """检查是否可以处理指定文件类型"""
        file_extension = Path(file_path).suffix.lower()
        return file_extension in self.supported_extensions

    def process_document(self, file_path: str) -> DocumentResult:
        """处理 Markdown 文档并提取所有内容"""
        try:
            logger.info(f"开始处理 Markdown 文档: {file_path}")

            # 读取 Markdown 文件
            with open(file_path, "r", encoding="utf-8") as f:
                md_content = f.read()

            # 提取各种内容
            text_chunks = self.extract_text_chunks(md_content)
            images = self.extract_images(md_content)
            tables = self.extract_tables(md_content)
            formulas = self.extract_formulas(md_content)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=1,  # Markdown 文件视为单页
                processing_status="completed",
            )

            logger.info(
                f"成功处理 Markdown 文档，提取了 {len(text_chunks)} 个文本块，"
                f"{len(images)} 个图片，{len(tables)} 个表格，{len(formulas)} 个公式"
            )
            return result

        except Exception as e:
            logger.error(f"处理 Markdown 文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"Markdown 处理失败: {e}")

    def extract_text_chunks(self, document_content: str) -> List[TextChunk]:
        """从 Markdown 文档中提取文本块，保持结构信息"""
        chunks = []
        lines = document_content.split("\n")

        current_chunk = ""
        current_type = "text"
        paragraph_index = 0
        in_code_block = False
        code_block_lang = ""

        i = 0
        while i < len(lines):
            line = lines[i]

            # 检查代码块
            if line.strip().startswith("```"):
                if in_code_block:
                    # 结束代码块
                    if current_chunk.strip():
                        chunk = TextChunk(
                            content=f"[代码块 {code_block_lang}] {current_chunk.strip()}",
                            page_number=1,
                            paragraph_index=paragraph_index,
                            position_x=0.0,
                            position_y=float(paragraph_index * 20),
                        )
                        chunks.append(chunk)
                        paragraph_index += 1
                    current_chunk = ""
                    in_code_block = False
                    code_block_lang = ""
                else:
                    # 开始代码块
                    if current_chunk.strip():
                        chunk = TextChunk(
                            content=f"[{current_type}] {current_chunk.strip()}",
                            page_number=1,
                            paragraph_index=paragraph_index,
                            position_x=0.0,
                            position_y=float(paragraph_index * 20),
                        )
                        chunks.append(chunk)
                        paragraph_index += 1

                    current_chunk = ""
                    in_code_block = True
                    code_block_lang = line.strip()[3:].strip() or "代码"
                    current_type = "code"
                i += 1
                continue

            if in_code_block:
                current_chunk += line + "\n"
                i += 1
                continue

            # 检查标题
            if line.strip().startswith("#"):
                # 保存之前的块
                if current_chunk.strip():
                    chunk = TextChunk(
                        content=f"[{current_type}] {current_chunk.strip()}",
                        page_number=1,
                        paragraph_index=paragraph_index,
                        position_x=0.0,
                        position_y=float(paragraph_index * 20),
                    )
                    chunks.append(chunk)
                    paragraph_index += 1

                # 处理标题
                level = len(line) - len(line.lstrip("#"))
                title_text = line.strip("#").strip()
                chunk = TextChunk(
                    content=f"[{level}级标题] {title_text}",
                    page_number=1,
                    paragraph_index=paragraph_index,
                    position_x=0.0,
                    position_y=float(paragraph_index * 20),
                )
                chunks.append(chunk)
                paragraph_index += 1
                current_chunk = ""
                current_type = "text"

            # 检查列表项
            elif re.match(r"^\s*[-*+]\s", line) or re.match(r"^\s*\d+\.\s", line):
                # 保存之前的块
                if current_chunk.strip():
                    chunk = TextChunk(
                        content=f"[{current_type}] {current_chunk.strip()}",
                        page_number=1,
                        paragraph_index=paragraph_index,
                        position_x=0.0,
                        position_y=float(paragraph_index * 20),
                    )
                    chunks.append(chunk)
                    paragraph_index += 1

                # 处理列表项
                list_text = re.sub(r"^\s*[-*+]\s", "", line)
                list_text = re.sub(r"^\s*\d+\.\s", "", list_text)
                chunk = TextChunk(
                    content=f"[列表项] {list_text.strip()}",
                    page_number=1,
                    paragraph_index=paragraph_index,
                    position_x=0.0,
                    position_y=float(paragraph_index * 20),
                )
                chunks.append(chunk)
                paragraph_index += 1
                current_chunk = ""
                current_type = "text"

            # 检查引用
            elif line.strip().startswith(">"):
                # 保存之前的块
                if current_chunk.strip():
                    chunk = TextChunk(
                        content=f"[{current_type}] {current_chunk.strip()}",
                        page_number=1,
                        paragraph_index=paragraph_index,
                        position_x=0.0,
                        position_y=float(paragraph_index * 20),
                    )
                    chunks.append(chunk)
                    paragraph_index += 1

                # 处理引用
                quote_text = line.strip(">").strip()
                if quote_text:
                    chunk = TextChunk(
                        content=f"[引用] {quote_text}",
                        page_number=1,
                        paragraph_index=paragraph_index,
                        position_x=0.0,
                        position_y=float(paragraph_index * 20),
                    )
                    chunks.append(chunk)
                    paragraph_index += 1
                current_chunk = ""
                current_type = "text"

            # 空行 - 段落分隔
            elif line.strip() == "":
                if current_chunk.strip():
                    chunk = TextChunk(
                        content=f"[{current_type}] {current_chunk.strip()}",
                        page_number=1,
                        paragraph_index=paragraph_index,
                        position_x=0.0,
                        position_y=float(paragraph_index * 20),
                    )
                    chunks.append(chunk)
                    paragraph_index += 1
                    current_chunk = ""
                    current_type = "text"

            # 普通文本行
            else:
                current_chunk += line + "\n"

            i += 1

        # 处理最后的块
        if current_chunk.strip():
            chunk = TextChunk(
                content=f"[{current_type}] {current_chunk.strip()}",
                page_number=1,
                paragraph_index=paragraph_index,
                position_x=0.0,
                position_y=float(paragraph_index * 20),
            )
            chunks.append(chunk)

        return chunks

    def extract_images(self, document_content: str) -> List[ImageData]:
        """从 Markdown 文档中提取图片引用"""
        images = []

        # Markdown 图片语法: ![alt text](image_url "title")
        image_pattern = r"!\[([^\]]*)\]\(([^)]+)(?:\s+[\"']([^\"']*)[\"'])?\)"
        matches = re.finditer(image_pattern, document_content)

        for i, match in enumerate(matches):
            alt_text = match.group(1)
            image_url = match.group(2)
            title = match.group(3) if match.group(3) else ""

            # 构建图片描述
            description = ""
            if alt_text:
                description += f"Alt: {alt_text}"
            if title:
                description += f" Title: {title}" if description else f"Title: {title}"
            if not description:
                description = "图片"

            image_data = ImageData(
                image_path=image_url,
                page_number=1,
                position_x=0.0,
                position_y=float(i * 100),
                width=0.0,  # Markdown 中通常没有尺寸信息
                height=0.0,
                ocr_text=description,
            )
            images.append(image_data)

        return images

    def extract_tables(self, document_content: str) -> List[TableData]:
        """从 Markdown 文档中提取表格"""
        tables = []
        lines = document_content.split("\n")

        i = 0
        table_index = 0

        while i < len(lines):
            line = lines[i].strip()

            # 检查是否是表格行（包含 | 分隔符）
            if "|" in line and line.count("|") >= 2:
                table_lines = []

                # 收集表格行
                while i < len(lines) and "|" in lines[i]:
                    table_lines.append(lines[i].strip())
                    i += 1

                if len(table_lines) >= 2:  # 至少需要表头和分隔行
                    table_data = self._parse_markdown_table(table_lines)
                    if table_data:
                        tables.append(table_data)
                        table_index += 1
                continue

            i += 1

        return tables

    def _parse_markdown_table(self, table_lines: List[str]) -> TableData:
        """解析 Markdown 表格"""
        try:
            # 解析表头
            header_line = table_lines[0]
            headers = [cell.strip() for cell in header_line.split("|") if cell.strip()]

            # 跳过分隔行（第二行）
            if len(table_lines) < 2:
                return None

            # 解析数据行
            table_rows = []
            for line in table_lines[2:]:  # 跳过表头和分隔行
                if line.strip():
                    cells = [cell.strip() for cell in line.split("|") if cell.strip()]
                    if cells:
                        table_rows.append(cells)

            if not table_rows:
                return None

            # 创建结构化数据
            structured_data = {
                "headers": headers,
                "rows": table_rows,
                "row_count": len(table_rows),
                "col_count": len(headers),
            }

            # 生成表格文本
            table_text = self._format_table_as_text(structured_data)
            description = f"Markdown表格包含 {len(table_rows)} 行 {len(headers)} 列"

            if headers:
                headers_text = "、".join(headers[:3])
                if len(headers) > 3:
                    headers_text += "等"
                description += f"，表头包括：{headers_text}"

            return TableData(
                page_number=1,
                position_x=0.0,
                position_y=0.0,
                table_data=structured_data,
                table_text=f"{description}\n\n{table_text}",
            )

        except Exception as e:
            logger.warning(f"解析 Markdown 表格失败: {e}")
            return None

    def _format_table_as_text(self, structured_data: dict) -> str:
        """将结构化表格数据格式化为文本"""
        text_lines = []

        # 添加表头
        if structured_data["headers"]:
            header_line = " | ".join(structured_data["headers"])
            text_lines.append(header_line)
            text_lines.append("-" * len(header_line))

        # 添加数据行
        for row in structured_data["rows"]:
            text_lines.append(" | ".join(row))

        return "\n".join(text_lines)

    def extract_formulas(self, document_content: str) -> List[FormulaData]:
        """从 Markdown 文档中提取数学公式"""
        formulas = []
        formula_index = 0

        # LaTeX 数学公式模式
        latex_patterns = [
            (r"\$\$", r"\$\$"),  # 块级公式
            (r"\$", r"\$"),  # 行内公式
            (r"\\\[", r"\\\]"),  # 块级公式
            (r"\\\(", r"\\\)"),  # 行内公式
        ]

        for start_delim, end_delim in latex_patterns:
            pattern = re.escape(start_delim) + r"(.*?)" + re.escape(end_delim)
            matches = re.finditer(pattern, document_content, re.DOTALL)

            for match in matches:
                formula_content = match.group(1).strip()
                if formula_content:
                    formula_type = (
                        "块级公式" if start_delim in ["$$", r"\["] else "行内公式"
                    )

                    formula_data = FormulaData(
                        page_number=1,
                        position_x=0.0,
                        position_y=float(formula_index * 50),
                        latex_content=formula_content,
                        text_description=f"{formula_type}: {formula_content[:50]}...",
                    )
                    formulas.append(formula_data)
                    formula_index += 1

        # 查找代码块中的数学表达式
        code_block_pattern = r"```(?:math|latex|tex)\n(.*?)\n```"
        matches = re.finditer(code_block_pattern, document_content, re.DOTALL)

        for match in matches:
            formula_content = match.group(1).strip()
            if formula_content:
                formula_data = FormulaData(
                    page_number=1,
                    position_x=0.0,
                    position_y=float(formula_index * 50),
                    latex_content=formula_content,
                    text_description=f"数学代码块: {formula_content[:50]}...",
                )
                formulas.append(formula_data)
                formula_index += 1

        return formulas
