"""
RTF 文档处理器
使用 striprtf 处理 RTF 文档，提取文本内容
"""

import logging
from pathlib import Path
from typing import Any, List

try:
    from striprtf.striprtf import rtf_to_text
except ImportError:
    rtf_to_text = None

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


class RTFProcessor(DocumentProcessor):
    """RTF 文档处理器，使用 striprtf 处理 RTF 文档"""

    supported_extensions = [".rtf"]

    def __init__(self):
        if rtf_to_text is None:
            logger.warning("striprtf 未安装，RTF 处理功能不可用")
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
        """处理 RTF 文档并提取所有内容"""
        if not self.available:
            raise ProcessingFailedError("striprtf 未安装，无法处理 RTF 文件")

        try:
            logger.info(f"开始处理 RTF 文档: {file_path}")

            # 读取 RTF 文件
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                rtf_content = f.read()

            # 转换 RTF 到纯文本
            plain_text = rtf_to_text(rtf_content)

            # 提取文本块
            text_chunks = self.extract_text_chunks(plain_text)

            # RTF 文件通常不包含图片、表格或公式（或者很难提取）
            images = self.extract_images(plain_text)
            tables = self.extract_tables(plain_text)
            formulas = self.extract_formulas(plain_text)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=1,  # RTF 文件视为单页
                processing_status="completed",
            )

            logger.info(f"成功处理 RTF 文档，提取了 {len(text_chunks)} 个文本块")
            return result

        except Exception as e:
            logger.error(f"处理 RTF 文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"RTF 处理失败: {e}")

    def extract_text_chunks(self, document_content: str) -> List[TextChunk]:
        """从 RTF 文档中提取文本块"""
        chunks = []

        # 按段落分割文本
        paragraphs = document_content.split("\n\n")

        for i, paragraph in enumerate(paragraphs):
            paragraph = paragraph.strip()
            if paragraph:  # 跳过空段落
                # 如果段落很长，分割成较小的块
                if len(paragraph) > 1000:
                    sub_chunks = self._split_long_text(paragraph, 800)
                    for j, sub_text in enumerate(sub_chunks):
                        chunk = TextChunk(
                            content=sub_text,
                            page_number=1,
                            paragraph_index=i,
                            position_x=0.0,
                            position_y=float(i * 20 + j * 5),
                        )
                        chunks.append(chunk)
                else:
                    chunk = TextChunk(
                        content=paragraph,
                        page_number=1,
                        paragraph_index=i,
                        position_x=0.0,
                        position_y=float(i * 20),
                    )
                    chunks.append(chunk)

        # 如果没有找到段落，将整个内容作为一个块
        if not chunks and document_content.strip():
            chunk = TextChunk(
                content=document_content.strip(),
                page_number=1,
                paragraph_index=0,
                position_x=0.0,
                position_y=0.0,
            )
            chunks.append(chunk)

        return chunks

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

    def extract_images(self, document_content: Any) -> List[ImageData]:
        """从 RTF 文档中提取图片"""
        # RTF 转换为纯文本后不包含图片信息
        # 如果需要提取图片，需要直接解析 RTF 格式，这比较复杂
        return []

    def extract_tables(self, document_content: Any) -> List[TableData]:
        """从 RTF 文档中提取表格"""
        tables = []

        # 尝试识别简单的表格格式（制表符分隔或多个空格分隔）
        lines = document_content.split("\n")
        potential_table_lines = []

        for line in lines:
            line = line.strip()
            if line and ("\t" in line or "  " in line):  # 包含制表符或多个空格
                # 检查是否可能是表格行
                if len(line.split()) >= 2:  # 至少两列
                    potential_table_lines.append(line)
            elif potential_table_lines:
                # 如果遇到非表格行且已有潜在表格行，处理这个表格
                if len(potential_table_lines) >= 2:  # 至少两行才算表格
                    table_data = self._parse_simple_table(potential_table_lines)
                    if table_data:
                        tables.append(table_data)
                potential_table_lines = []

        # 处理文档末尾的表格
        if len(potential_table_lines) >= 2:
            table_data = self._parse_simple_table(potential_table_lines)
            if table_data:
                tables.append(table_data)

        return tables

    def _parse_simple_table(self, lines: List[str]) -> TableData:
        """解析简单的表格格式"""
        try:
            table_rows = []

            for line in lines:
                # 尝试不同的分隔符
                if "\t" in line:
                    cells = line.split("\t")
                else:
                    # 按多个空格分割
                    cells = [cell.strip() for cell in line.split("  ") if cell.strip()]

                if cells:
                    table_rows.append(cells)

            if table_rows:
                # 生成表格的文本表示
                table_text = ""
                for row in table_rows:
                    table_text += " | ".join(row) + "\n"

                # 生成表格描述
                description = f"表格包含 {len(table_rows)} 行"
                if table_rows:
                    description += f" {len(table_rows[0])} 列"

                return TableData(
                    page_number=1,
                    position_x=0.0,
                    position_y=0.0,
                    table_data={
                        "rows": table_rows,
                        "row_count": len(table_rows),
                        "col_count": len(table_rows[0]) if table_rows else 0,
                        "description": description,
                    },
                    table_text=f"{description}\n\n{table_text.strip()}",
                )

        except Exception as e:
            logger.warning(f"解析表格失败: {e}")

        return None

    def extract_formulas(self, document_content: Any) -> List[FormulaData]:
        """从 RTF 文档中提取数学公式"""
        formulas = []

        # 尝试识别简单的数学表达式
        lines = document_content.split("\n")

        for i, line in enumerate(lines):
            line = line.strip()
            if self._contains_math_expression(line):
                formula_data = FormulaData(
                    page_number=1,
                    position_x=0.0,
                    position_y=float(i * 20),
                    latex_content=line,  # 简单处理，直接使用原文本
                    text_description=f"数学表达式: {line}",
                )
                formulas.append(formula_data)

        return formulas

    def _contains_math_expression(self, text: str) -> bool:
        """检查文本是否包含数学表达式"""
        # 简单的数学表达式识别
        math_indicators = [
            "=",
            "+",
            "-",
            "*",
            "/",
            "^",
            "√",
            "∑",
            "∫",
            "sin",
            "cos",
            "tan",
            "log",
            "ln",
            "exp",
            "α",
            "β",
            "γ",
            "δ",
            "π",
            "θ",
            "λ",
            "μ",
            "σ",
        ]

        text_lower = text.lower()

        # 检查是否包含数学符号或函数
        has_math_symbol = any(symbol in text for symbol in math_indicators)

        # 检查是否包含数字和运算符的组合
        has_number_operation = any(
            op in text for op in ["=", "+", "-", "*", "/"]
        ) and any(c.isdigit() for c in text)

        return has_math_symbol or has_number_operation
