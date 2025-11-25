"""
DOCX 文档处理器
使用 python-docx 处理 Word 文档，提取文本、图片、表格等内容
"""

import logging
import os
import tempfile
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import chardet  # 用于字符编码检测
    import docx2txt  # 用于处理旧版.doc文件
    import olefile  # 用于处理OLE复合文档
    from docx import Document
    from docx.document import Document as DocumentType
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.shared import Inches
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    from PIL import Image
except ImportError:
    Document = None
    DocumentType = None
    CT_Tbl = None
    CT_P = None
    Inches = None
    Table = None
    Paragraph = None
    Image = None
    docx2txt = None
    chardet = None
    olefile = None

from ..document_processor import (
    DocumentProcessor,
    DocumentResult,
    FormulaData,
    ImageData,
    ProcessingFailedError,
    TableData,
    TextChunk,
)
from ..formula_processor import FormulaProcessor, get_formula_processor
from ..image_processor import ImageProcessor, get_image_processor
from ..ocr_service import OCRService, get_ocr_service
from ..table_processor import TableProcessor, get_table_processor

logger = logging.getLogger(__name__)


class DOCXProcessor(DocumentProcessor):
    """DOCX 文档处理器，使用 python-docx 处理 Word 文档"""

    supported_extensions = [".docx", ".doc"]

    def __init__(
        self,
        storage_path: str = "storage/documents",
        image_processor: ImageProcessor = None,
        ocr_service: OCRService = None,
        table_processor: TableProcessor = None,
        formula_processor: FormulaProcessor = None,
    ):
        if Document is None or Image is None or docx2txt is None:
            logger.warning(
                "python-docx、docx2txt 或 Pillow 未安装，DOCX 处理功能不可用"
            )
            self.available = False
        else:
            self.available = True

        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # 图片处理和OCR服务
        self.image_processor = image_processor or get_image_processor()
        self.ocr_service = ocr_service or get_ocr_service()

        # 表格和公式处理服务
        self.table_processor = table_processor or get_table_processor()
        self.formula_processor = formula_processor or get_formula_processor()

    def can_process(self, file_path: str) -> bool:
        """检查是否可以处理指定文件类型"""
        if not self.available:
            return False

        file_extension = Path(file_path).suffix.lower()
        # 支持 .docx（使用python-docx）和 .doc（使用docx2txt）
        return file_extension in [".docx", ".doc"]

    def process_document(self, file_path: str) -> DocumentResult:
        """处理 DOC/DOCX 文档并提取所有内容"""
        if not self.available:
            raise ProcessingFailedError(
                "python-docx 或 docx2txt 未安装，无法处理文档文件"
            )

        try:
            file_extension = Path(file_path).suffix.lower()
            logger.info(f"开始处理 {file_extension.upper()} 文档: {file_path}")

            if file_extension == ".doc":
                # 处理旧版 .doc 文件
                return self._process_doc_file(file_path)
            else:
                # 处理 .docx 文件
                return self._process_docx_file(file_path)

        except Exception as e:
            logger.error(f"处理文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"文档处理失败: {e}")

    def _process_docx_file(self, file_path: str) -> DocumentResult:
        """处理 .docx 文件"""
        # 打开 DOCX 文档
        doc = Document(file_path)

        # 提取各种内容
        text_chunks = self.extract_text_chunks(doc)
        images = self.extract_images(doc)
        tables = self.extract_tables(doc)
        formulas = self.extract_formulas(doc)

        result = DocumentResult(
            text_chunks=text_chunks,
            images=images,
            tables=tables,
            formulas=formulas,
            total_pages=1,  # DOCX 没有固定页面概念，设为1
            processing_status="completed",
        )

        logger.info(
            f"成功处理 DOCX 文档，提取了 {len(text_chunks)} 个文本块，"
            f"{len(images)} 个图片，{len(tables)} 个表格，{len(formulas)} 个公式"
        )
        return result

    def _process_doc_file(self, file_path: str) -> DocumentResult:
        """处理 .doc 文件（旧版格式）"""
        try:
            # 首先验证文件是否为有效的 DOC 文件
            if not self._is_valid_doc_file(file_path):
                logger.warning(f"文件可能不是有效的 .doc 格式: {file_path}")
                # 尝试作为普通文本处理
                return self._process_as_text_fallback(file_path)

            # 检查文件是否实际上是ZIP格式（可能是误命名的.docx文件）
            try:
                with open(file_path, "rb") as f:
                    header = f.read(4)
                    if header.startswith(b"\x50\x4b"):  # ZIP 格式
                        logger.info(
                            f"检测到 .doc 文件实际是ZIP格式，尝试按DOCX处理: {file_path}"
                        )
                        try:
                            # 尝试按DOCX格式处理
                            return self._process_docx_file(file_path)
                        except Exception as docx_zip_error:
                            logger.warning(
                                f"按DOCX处理ZIP格式的.doc文件失败: {docx_zip_error}"
                            )
                            # 继续使用docx2txt尝试
            except Exception:
                pass  # 忽略文件头检查的错误，继续正常处理

            # 优先尝试增强的DOC处理方法（针对中文优化）
            enhanced_result = self._process_doc_with_encoding_detection(file_path)
            if enhanced_result:
                return enhanced_result

            # 使用 docx2txt 提取文本内容（作为备用方案）
            try:
                text_content = docx2txt.process(file_path)
                # 检查是否有乱码（中文字符范围）
                if text_content and self._contains_chinese_garbled_text(text_content):
                    logger.warning(
                        f"检测到可能的中文乱码，使用备用处理方案: {file_path}"
                    )
                    return self._process_as_text_fallback(file_path)
            except Exception as docx_error:
                # docx2txt 无法处理此文件（可能不是标准的二进制格式）
                if (
                    "zip" in str(docx_error).lower()
                    or "not a zip file" in str(docx_error).lower()
                ):
                    logger.info(
                        f"docx2txt 无法处理该 .doc 文件，使用备用文本处理方案: {file_path}"
                    )
                    return self._process_as_text_fallback(file_path)
                else:
                    # 其他未知错误，重新抛出
                    raise docx_error

            if not text_content or not text_content.strip():
                logger.warning(f"从 .doc 文件中未提取到文本内容: {file_path}")
                # 尝试备用方案
                return self._process_as_text_fallback(file_path)

            # 将文本分割成块
            text_chunks = self._create_text_chunks_from_content(text_content)

            # 对于 .doc 文件，我们无法提取图片、表格和公式，只能提取文本
            result = DocumentResult(
                text_chunks=text_chunks,
                images=[],  # .doc 文件暂不支持图片提取
                tables=[],  # .doc 文件暂不支持表格提取
                formulas=[],  # .doc 文件暂不支持公式提取
                total_pages=1,
                processing_status="completed",
            )

            logger.info(f"成功处理 DOC 文档，提取了 {len(text_chunks)} 个文本块")
            return result

        except Exception as e:
            logger.error(f"处理 DOC 文档失败 {file_path}: {e}")
            # 如果是其他未处理的异常，尝试最后的备用方案
            try:
                logger.info(f"尝试最后的备用文本处理方案: {file_path}")
                return self._process_as_text_fallback(file_path)
            except Exception as fallback_error:
                logger.error(f"备用处理方案也失败: {fallback_error}")
                raise ProcessingFailedError(
                    f"DOC 处理失败，所有方案都无法处理该文件: {e}"
                )

    def _create_text_chunks_from_content(self, content: str) -> List[TextChunk]:
        """从文本内容创建文本块"""
        chunks = []

        # 按段落分割
        paragraphs = content.split("\n\n")

        for i, paragraph in enumerate(paragraphs):
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            # 如果段落太长，进一步分割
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

        return chunks

    def extract_text_chunks(self, doc: DocumentType) -> List[TextChunk]:
        """从 DOCX 文档中提取文本块，包含格式信息"""
        chunks = []
        paragraph_index = 0

        # 遍历文档中的所有元素（段落和表格）
        for element in doc.element.body:
            if isinstance(element, CT_P):
                # 处理段落
                paragraph = Paragraph(element, doc)
                text = paragraph.text.strip()

                if text:  # 跳过空段落
                    # 提取格式信息
                    format_info = self._extract_paragraph_format(paragraph)

                    # 如果段落很长，分割成较小的块
                    if len(text) > 1000:
                        sub_chunks = self._split_long_text(text, 800)
                        for i, sub_text in enumerate(sub_chunks):
                            chunk = TextChunk(
                                content=f"{format_info}{sub_text}",
                                page_number=1,
                                paragraph_index=paragraph_index,
                                position_x=0.0,
                                position_y=float(paragraph_index * 20 + i * 5),
                            )
                            chunks.append(chunk)
                    else:
                        chunk = TextChunk(
                            content=f"{format_info}{text}",
                            page_number=1,
                            paragraph_index=paragraph_index,
                            position_x=0.0,
                            position_y=float(paragraph_index * 20),
                        )
                        chunks.append(chunk)

                    paragraph_index += 1

        return chunks

    def _extract_paragraph_format(self, paragraph: Paragraph) -> str:
        """提取段落格式信息"""
        format_info = ""

        # 检查段落样式
        if paragraph.style and paragraph.style.name:
            if "Heading" in paragraph.style.name:
                format_info += f"[标题 {paragraph.style.name}] "
            elif paragraph.style.name == "List Paragraph":
                format_info += "[列表项] "

        # 检查对齐方式
        if paragraph.alignment:
            alignment_map = {0: "左对齐", 1: "居中", 2: "右对齐", 3: "两端对齐"}
            if paragraph.alignment.value in alignment_map:
                format_info += f"[{alignment_map[paragraph.alignment.value]}] "

        return format_info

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

    def extract_images(self, doc: DocumentType) -> List[ImageData]:
        """从 DOCX 文档中提取并保存图片"""
        images = []
        image_index = 0

        try:
            # 遍历文档中的所有关系，查找图片
            for rel_id, rel in doc.part.rels.items():
                if "image" in rel.target_ref:
                    try:
                        # 获取图片二进制数据
                        image_part = rel.target_part
                        image_bytes = image_part.blob

                        # 生成唯一的图片文件名
                        image_filename = (
                            f"docx_image_{uuid.uuid4().hex[:8]}_{image_index}.png"
                        )
                        image_path = self.storage_path / image_filename

                        # 使用 PIL 处理图片
                        try:
                            with Image.open(BytesIO(image_bytes)) as img:
                                original_mode = img.mode
                                logger.debug(
                                    f"处理DOCX图片: 原始模式={original_mode}, 尺寸={img.size}"
                                )

                                # 安全地转换为 RGB 模式（避免alpha通道问题）
                                if img.mode in ("RGBA", "LA", "P"):
                                    # 创建白色背景
                                    bg = Image.new("RGB", img.size, (255, 255, 255))

                                    # 处理调色板模式
                                    if img.mode == "P":
                                        # 检查是否有透明度
                                        if "transparency" in img.info:
                                            img = img.convert("RGBA")
                                        else:
                                            img = img.convert("RGB")

                                    # 如果图片仍然有alpha通道，合成到白色背景
                                    if img.mode in ("RGBA", "LA"):
                                        bg.paste(
                                            img,
                                            mask=img.split()[
                                                -1
                                            ],  # 使用alpha通道作为遮罩
                                        )
                                        img = bg
                                    elif img.mode == "RGB":
                                        # 如果已经是RGB，直接使用
                                        pass
                                    else:
                                        # 其他情况，直接转换为RGB
                                        img = img.convert("RGB")

                                elif img.mode not in ("RGB", "L"):
                                    # 其他模式转换为RGB
                                    img = img.convert("RGB")

                                # 保存图片
                                img.save(image_path, "PNG", quality=95, optimize=True)

                                final_mode = img.mode
                                logger.debug(
                                    f"DOCX图片处理成功: {original_mode}→{final_mode}, 尺寸={img.size}"
                                )

                        except Exception as img_error:
                            logger.warning(f"DOCX图片处理失败: {img_error}")
                            # 尝试简单转换
                            try:
                                with Image.open(BytesIO(image_bytes)) as simple_img:
                                    simple_img = simple_img.convert("RGB")
                                    simple_img.save(image_path, "PNG")
                                    logger.debug("DOCX图片简单转换成功")
                            except Exception as simple_error:
                                logger.warning(
                                    f"DOCX图片简单转换也失败: {simple_error}"
                                )
                                continue

                            # 获取图片尺寸
                            width, height = img.size

                            # OCR已禁用，不提取图片文字
                            ocr_text = None
                            logger.debug(f"跳过OCR处理 (图片 {image_index}): OCR已禁用")

                            # 创建图片数据对象
                            image_data = ImageData(
                                image_path=str(image_path),
                                page_number=1,  # DOCX 没有页面概念
                                position_x=0.0,
                                position_y=float(image_index * 100),  # 估算位置
                                width=float(width),
                                height=float(height),
                                ocr_text=ocr_text,
                            )
                            images.append(image_data)

                            logger.info(
                                f"成功提取并保存图片: {image_path} ({width}x{height})"
                            )
                            image_index += 1

                    except Exception as e:
                        logger.warning(f"提取图片失败 (索引 {image_index}): {e}")
                        continue

        except Exception as e:
            logger.error(f"遍历图片关系时出错: {e}")

        return images

    def extract_tables(self, doc: DocumentType) -> List[TableData]:
        """从 DOCX 文档中提取表格结构和数据"""
        tables = []

        for table_index, table in enumerate(doc.tables):
            try:
                # 提取表格数据和结构信息
                table_data = []
                headers = []

                # 处理表格行
                for row_index, row in enumerate(table.rows):
                    row_data = []
                    for cell_index, cell in enumerate(row.cells):
                        cell_text = cell.text.strip()

                        # 提取单元格格式信息
                        cell_info = {
                            "text": cell_text,
                            "row": row_index,
                            "col": cell_index,
                        }

                        # 检查是否为合并单元格
                        if hasattr(cell, "_tc") and cell._tc is not None:
                            # 检查合并信息
                            tc = cell._tc
                            if tc.get(
                                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}gridSpan"
                            ):
                                cell_info["colspan"] = int(
                                    tc.get(
                                        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}gridSpan"
                                    )
                                )
                            if tc.get(
                                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}vMerge"
                            ):
                                cell_info["rowspan"] = 1  # 简化处理

                        row_data.append(cell_info)

                    table_data.append(row_data)

                    # 第一行作为表头
                    if row_index == 0:
                        headers = [cell["text"] for cell in row_data]

                # 转换为简单的二维数组格式供表格处理器使用
                simple_table_data = []
                for row in table_data:
                    simple_row = [cell["text"] for cell in row]
                    simple_table_data.append(simple_row)

                # 使用新的表格处理器处理数据
                structured_data = self.table_processor.extract_table_structure(
                    simple_table_data
                )

                # 生成表格的文本表示和描述
                table_text = self.table_processor.convert_to_csv(structured_data)
                if not table_text:
                    table_text = self._format_table_as_text(
                        {"headers": headers, "rows": table_data}
                    )

                table_description = self.table_processor.generate_table_summary(
                    structured_data
                )

                table_obj = TableData(
                    page_number=1,
                    position_x=0.0,
                    position_y=float(table_index * 150),
                    table_data=structured_data,
                    table_text=f"{table_description}\n\n{table_text}",
                )
                tables.append(table_obj)

                logger.info(
                    f"成功提取表格 {table_index + 1}: {len(table_data)} 行 x {structured_data['col_count']} 列"
                )

            except Exception as e:
                logger.warning(f"提取表格失败 (表格 {table_index}): {e}")
                continue

        return tables

    def _format_table_as_text(self, structured_data: Dict) -> str:
        """将结构化表格数据格式化为文本"""
        text_lines = []

        # 添加表头
        if structured_data["headers"]:
            header_line = " | ".join(structured_data["headers"])
            text_lines.append(header_line)
            text_lines.append("-" * len(header_line))

        # 添加数据行
        for row in structured_data["rows"]:
            row_texts = [
                cell["text"] if isinstance(cell, dict) else str(cell) for cell in row
            ]
            text_lines.append(" | ".join(row_texts))

        return "\n".join(text_lines)

    def _generate_table_description(self, structured_data: Dict) -> str:
        """生成表格的描述信息"""
        row_count = structured_data["row_count"]
        col_count = structured_data["col_count"]

        description = f"表格包含 {row_count} 行 {col_count} 列"

        if structured_data["headers"]:
            headers_text = "、".join(structured_data["headers"][:3])  # 只显示前3个表头
            if len(structured_data["headers"]) > 3:
                headers_text += "等"
            description += f"，表头包括：{headers_text}"

        return description

    def extract_formulas(self, doc: DocumentType) -> List[FormulaData]:
        """从 DOCX 文档中提取数学公式"""
        formulas = []
        formula_index = 0

        try:
            # 遍历文档中的所有段落，查找数学对象
            for paragraph in doc.paragraphs:
                # 方法1: 检查段落中的数学对象 (OMML)
                math_elements = self._find_math_elements(paragraph)

                for math_element in math_elements:
                    try:
                        # 提取公式内容
                        formula_content = self._extract_formula_content(math_element)

                        if formula_content:
                            # 使用新的公式处理器转换和生成描述
                            latex_content = self.formula_processor.convert_to_latex(
                                formula_content
                            )
                            text_description = (
                                self.formula_processor.generate_formula_description(
                                    latex_content
                                )
                            )

                            formula_data = FormulaData(
                                page_number=1,
                                position_x=0.0,
                                position_y=float(formula_index * 50),
                                latex_content=latex_content,
                                text_description=text_description,
                            )
                            formulas.append(formula_data)
                            formula_index += 1

                            logger.info(
                                f"成功提取公式 {formula_index}: {formula_content[:50]}..."
                            )

                    except Exception as e:
                        logger.warning(f"处理公式时出错 (索引 {formula_index}): {e}")
                        continue

                # 方法2: 在段落文本中检测公式
                paragraph_text = paragraph.text
                if paragraph_text.strip():
                    detected_formulas = self.formula_processor.detect_formulas_in_text(
                        paragraph_text
                    )

                    for detected_formula in detected_formulas:
                        try:
                            formula_data = FormulaData(
                                page_number=1,
                                position_x=0.0,
                                position_y=float(formula_index * 50),
                                latex_content=detected_formula["latex_content"],
                                text_description=self.formula_processor.generate_formula_description(
                                    detected_formula["latex_content"]
                                ),
                            )
                            formulas.append(formula_data)
                            formula_index += 1

                            logger.info(
                                f"从文本中检测到公式 {formula_index}: {detected_formula['content'][:50]}..."
                            )

                        except Exception as e:
                            logger.warning(f"处理检测到的公式时出错: {e}")
                            continue

        except Exception as e:
            logger.warning(f"提取公式失败: {e}")

        return formulas

    def _find_math_elements(self, paragraph: Paragraph) -> List:
        """在段落中查找数学元素"""
        math_elements = []

        try:
            # 查找 OMML (Office Math Markup Language) 元素
            for run in paragraph.runs:
                if hasattr(run, "_element"):
                    # 查找数学对象
                    math_nodes = run._element.xpath(
                        ".//m:oMath",
                        namespaces={
                            "m": "http://schemas.openxmlformats.org/officeDocument/2006/math"
                        },
                    )
                    math_elements.extend(math_nodes)

        except Exception as e:
            logger.debug(f"查找数学元素时出错: {e}")

        return math_elements

    def _extract_formula_content(self, math_element) -> str:
        """从数学元素中提取公式内容"""
        try:
            # 简化处理：提取数学元素的文本内容
            # 在实际应用中，可能需要更复杂的 OMML 到 LaTeX 转换
            if hasattr(math_element, "text"):
                return math_element.text
            else:
                # 尝试获取元素的文本内容
                text_content = ""
                for text_node in math_element.xpath(".//text()"):
                    text_content += text_node.strip()
                return text_content

        except Exception as e:
            logger.debug(f"提取公式内容时出错: {e}")
            return ""

    def _generate_formula_description(self, formula_content: str) -> str:
        """生成公式的文本描述"""
        if not formula_content:
            return "数学公式"

        # 简单的公式描述生成
        description = f"数学公式: {formula_content}"

        # 可以添加更智能的公式识别和描述
        if "=" in formula_content:
            description += " (等式)"
        elif any(op in formula_content for op in ["+", "-", "*", "/"]):
            description += " (算术表达式)"
        elif any(
            func in formula_content.lower() for func in ["sin", "cos", "tan", "log"]
        ):
            description += " (包含函数)"

        return description

    def _is_valid_doc_file(self, file_path: str) -> bool:
        """验证文件是否为有效的 .doc 文件"""
        try:
            # 检查文件大小
            file_size = Path(file_path).stat().st_size
            if file_size == 0:
                return False

            # 读取文件开头的字节来验证文件格式
            with open(file_path, "rb") as f:
                # 读取前几个字节
                header = f.read(8)

                # .doc 文件通常以特定的字节序列开始
                # Microsoft Word 文档的魔术字节
                if len(header) >= 8:
                    # DOC 文件的各种可能格式
                    doc_signatures = [
                        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",  # 标准复合文档格式 (OLE2)
                        b"\x50\x4b\x03\x04",  # ZIP 格式（可能是被错误命名的 docx）
                        b"\x50\x4b\x05\x06",  # 空ZIP文件
                        b"\x50\x4b\x07\x08",  # ZIP文件的另一种标识
                    ]

                    # 检查是否匹配任何已知的文档格式
                    for signature in doc_signatures:
                        if header.startswith(signature):
                            return True

                    # 如果不匹配，检查是否包含一些文本特征
                    # 有时候 .doc 文件可能是文本文件
                    try:
                        # 尝试读取更多内容看是否是文本
                        f.seek(0)
                        sample = f.read(1024)
                        # 检查是否大部分是可打印字符
                        printable_ratio = sum(
                            1 for b in sample if 32 <= b <= 126 or b in [9, 10, 13]
                        ) / len(sample)
                        if (
                            printable_ratio > 0.7
                        ):  # 如果70%以上是可打印字符，可能是文本文件
                            return True
                    except:
                        pass

            return False

        except Exception as e:
            logger.warning(f"验证 DOC 文件格式时出错: {e}")
            return True  # 如果验证失败，假设文件有效，让后续处理决定

    def _process_doc_with_encoding_detection(
        self, file_path: str
    ) -> Optional[DocumentResult]:
        """增强的DOC文件处理方法，专门针对中文编码优化"""
        try:
            logger.info(f"尝试增强DOC处理方法（中文优化）: {file_path}")

            # 方法1: 使用OLE文件解析 - 最佳方法
            ole_result = self._extract_from_ole_compound(file_path)
            if ole_result:
                return ole_result

            # 方法2: 尝试使用 antiword 工具
            try:
                import shutil
                import subprocess

                if shutil.which("antiword"):
                    logger.info("使用 antiword 工具处理 DOC 文件")
                    result = subprocess.run(
                        ["antiword", "-t", file_path],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="ignore",
                    )
                    if result.returncode == 0 and result.stdout.strip():
                        text_content = result.stdout
                        # 验证内容质量
                        if self._is_valid_extracted_text(text_content):
                            text_chunks = self._create_text_chunks_from_content(
                                text_content
                            )
                            return DocumentResult(
                                text_chunks=text_chunks,
                                images=[],
                                tables=[],
                                formulas=[],
                                total_pages=1,
                                processing_status="completed",
                            )

            except Exception as e:
                logger.debug(f"antiword 处理失败: {e}")

            # 方法3: 回退到改进的编码检测方法
            return self._extract_doc_with_smart_encoding(file_path)

        except Exception as e:
            logger.warning(f"增强DOC处理方法失败: {e}")
            return None

    def _extract_from_ole_compound(self, file_path: str) -> Optional[DocumentResult]:
        """使用OLE文件解析器提取DOC文件内容"""
        try:
            if not olefile:
                logger.debug("olefile 库未安装，跳过OLE解析")
                return None

            logger.info(f"使用OLE复合文档解析器处理: {file_path}")

            # 检查是否为有效的OLE文件
            if not olefile.isOleFile(file_path):
                logger.debug("文件不是有效的OLE复合文档")
                return None

            # 打开OLE文件
            ole = olefile.OleFileIO(file_path)

            try:
                # 提取文本内容
                text_chunks = []
                images = []
                tables = []

                # 查找WordDocument流
                word_document_stream = self._find_stream(ole, "WordDocument")
                if word_document_stream:
                    logger.info(f"找到WordDocument流: {word_document_stream}")
                    try:
                        # 确保流路径格式正确
                        if isinstance(word_document_stream, list):
                            # 如果是列表形式的路径，直接使用
                            word_stream = ole.open(word_document_stream)
                        else:
                            # 如果是字符串，需要转换为列表形式
                            word_stream = ole.open([word_document_stream])

                        # 解析Word文档流
                        extracted_content = self._parse_word_document_stream(
                            word_stream, ole
                        )
                        word_stream.close()

                        if extracted_content:
                            text_chunks.extend(extracted_content.get("text_chunks", []))
                            images.extend(extracted_content.get("images", []))
                            tables.extend(extracted_content.get("tables", []))
                            logger.info(
                                f"WordDocument流解析成功: {len(text_chunks)}个文本块, {len(tables)}个表格"
                            )
                    except Exception as e:
                        logger.warning(f"解析WordDocument流失败: {e}")
                        # 如果WordDocument流解析失败，尝试其他流
                        logger.info("WordDocument流解析失败，尝试备用方法")
                        self._extract_from_alternative_streams(
                            ole, text_chunks, images, tables
                        )
                else:
                    # 如果没有找到WordDocument流，尝试其他方法
                    logger.info("未找到WordDocument流，尝试从其他流提取内容")
                    self._extract_from_alternative_streams(
                        ole, text_chunks, images, tables
                    )

                # 查找其他有用的流
                self._extract_additional_ole_streams(ole, text_chunks, images, tables)

                if text_chunks or images or tables:
                    result = DocumentResult(
                        text_chunks=text_chunks,
                        images=images,
                        tables=tables,
                        formulas=[],
                        total_pages=1,
                        processing_status="completed",
                    )
                    logger.info(
                        f"OLE解析成功: {len(text_chunks)}个文本块, {len(images)}个图片, {len(tables)}个表格"
                    )
                    return result

            finally:
                ole.close()

        except Exception as e:
            logger.warning(f"OLE复合文档解析失败: {e}")

        return None

    def _find_stream(self, ole, stream_name: str):
        """在OLE文档中查找指定名称的流"""
        try:
            # 列出所有流
            streams = ole.listdir()

            for stream_path in streams:
                # 处理流路径
                if isinstance(stream_path, list):
                    full_path = "/".join(stream_path)
                    last_part = stream_path[-1] if stream_path else ""
                else:
                    full_path = str(stream_path)
                    last_part = stream_path

                # 检查流名称匹配
                if (
                    stream_name.lower() in full_path.lower()
                    or stream_name.lower() in last_part.lower()
                ):
                    logger.debug(f"找到匹配的流: {full_path}")
                    return stream_path

            logger.debug(f"未找到流: {stream_name}")
            return None

        except Exception as e:
            logger.debug(f"查找流失败: {e}")
            return None

    def _extract_from_alternative_streams(
        self, ole, text_chunks: List, images: List, tables: List
    ):
        """当没有WordDocument流时，尝试从其他流提取内容"""
        try:
            streams = ole.listdir()
            logger.info(f"可用流: {[str(s) for s in streams]}")

            # 按优先级尝试不同的流
            priority_streams = ["0Table", "1Table", "Data", "Table"]

            for priority_stream in priority_streams:
                stream_path = self._find_stream(ole, priority_stream)
                if stream_path:
                    try:
                        logger.info(f"尝试从流 {priority_stream} 提取内容")
                        stream = ole.open(stream_path)
                        data = stream.read()
                        stream.close()

                        # 提取文本内容
                        text_content = self._extract_text_from_word_stream(data)
                        if text_content and len(text_content.strip()) > 20:
                            chunks = self._create_text_chunks_from_content(text_content)
                            text_chunks.extend(chunks)
                            logger.info(
                                f"从流 {priority_stream} 成功提取到 {len(chunks)} 个文本块"
                            )

                        # 尝试提取表格
                        table_content = self._extract_tables_from_word_stream(data, ole)
                        if table_content:
                            tables.extend(table_content)
                            logger.info(
                                f"从流 {priority_stream} 提取到 {len(table_content)} 个表格"
                            )

                    except Exception as e:
                        logger.debug(f"从流 {priority_stream} 提取失败: {e}")
                        continue

            # 如果主要流都没有内容，尝试所有可用流
            if not text_chunks:
                logger.info("主要流没有内容，尝试所有可用流")
                for stream_path in streams:
                    stream_name = (
                        "/".join(stream_path)
                        if isinstance(stream_path, list)
                        else str(stream_path)
                    )

                    # 跳过已知的元数据流
                    if any(
                        skip in stream_name.lower()
                        for skip in [
                            "summaryinformation",
                            "documentsummaryinformation",
                            "compobj",
                        ]
                    ):
                        continue

                    try:
                        stream = ole.open(stream_path)
                        data = stream.read()
                        stream.close()

                        if len(data) > 100:  # 只处理有意义大小的流
                            text_content = self._extract_text_from_word_stream(data)
                            if text_content and len(text_content.strip()) > 10:
                                chunks = self._create_text_chunks_from_content(
                                    text_content
                                )
                                if chunks:
                                    text_chunks.extend(chunks)
                                    logger.info(f"从流 {stream_name} 提取到文本内容")

                    except Exception as e:
                        logger.debug(f"从流 {stream_name} 提取失败: {e}")
                        continue

        except Exception as e:
            logger.warning(f"备用流提取失败: {e}")

    def _parse_word_document_stream(self, word_stream, ole) -> Optional[Dict]:
        """解析Word文档流"""
        try:
            # 读取Word文档流的内容
            data = word_stream.read()

            # Word文档流的基本结构解析
            # 这是一个简化的解析器，真实的Word文档格式非常复杂
            text_chunks = []
            tables = []
            images = []

            # 尝试从文档流中提取文本
            text_content = self._extract_text_from_word_stream(data)
            if text_content:
                chunks = self._create_text_chunks_from_content(text_content)
                text_chunks.extend(chunks)

            # 尝试提取表格信息
            table_content = self._extract_tables_from_word_stream(data, ole)
            if table_content:
                tables.extend(table_content)

            return {"text_chunks": text_chunks, "images": images, "tables": tables}

        except Exception as e:
            logger.debug(f"解析Word文档流失败: {e}")
            return None

    def _extract_text_from_word_stream(self, data: bytes) -> str:
        """从Word文档流中提取文本"""
        try:
            # Word文档的文本通常以Unicode或ANSI格式存储
            # 这里尝试多种编码方式

            text_parts = []

            # 查找可能的文本段
            # Word文档中文本段通常在特定偏移位置

            # 方法1: 查找Unicode文本段
            unicode_text = self._find_unicode_text_in_stream(data)
            if unicode_text:
                text_parts.append(unicode_text)

            # 方法2: 查找ANSI文本段
            ansi_text = self._find_ansi_text_in_stream(data)
            if ansi_text:
                text_parts.append(ansi_text)

            # 合并提取的文本
            combined_text = "\n".join(text_parts)

            # 清理文本
            if combined_text:
                return self._advanced_text_cleaning(combined_text)

            return ""

        except Exception as e:
            logger.debug(f"从Word流提取文本失败: {e}")
            return ""

    def _find_unicode_text_in_stream(self, data: bytes) -> str:
        """在数据流中查找Unicode文本"""
        try:
            import re

            text_parts = []

            # 方法1: 查找连续的Unicode文本段
            # 查找Unicode字符序列（包括中文字符范围）
            i = 0
            while i < len(data) - 3:  # 确保有足够字节
                try:
                    # 小端序Unicode字符检测
                    if i + 1 < len(data):
                        char_code = data[i] | (data[i + 1] << 8)

                        # 扩展字符范围检测
                        is_valid_char = (
                            0x4E00 <= char_code <= 0x9FFF  # 中文
                            or 0x0020 <= char_code <= 0x007E  # 基本ASCII
                            or 0x00A0 <= char_code <= 0x00FF  # 扩展ASCII
                            or 0x3000 <= char_code <= 0x303F  # 中文标点
                            or 0xFF00 <= char_code <= 0xFFEF  # 全角字符
                            or char_code in [0x000A, 0x000D, 0x0009]  # 换行符等
                        )

                        if is_valid_char:
                            # 找到有效字符，开始提取文本段
                            text_bytes = b""
                            j = i
                            consecutive_valid = 0

                            # 连续读取有效字符
                            while j < len(data) - 1:
                                char_code = data[j] | (data[j + 1] << 8)
                                is_current_valid = (
                                    0x4E00 <= char_code <= 0x9FFF
                                    or 0x0020 <= char_code <= 0x007E
                                    or 0x00A0 <= char_code <= 0x00FF
                                    or 0x3000 <= char_code <= 0x303F
                                    or 0xFF00 <= char_code <= 0xFFEF
                                    or char_code in [0x000A, 0x000D, 0x0009, 0x0000]
                                )

                                if is_current_valid:
                                    text_bytes += data[j : j + 2]
                                    consecutive_valid += 1
                                    j += 2
                                else:
                                    # 允许少量无效字符间隔
                                    if consecutive_valid > 3:
                                        break
                                    else:
                                        j += 2

                            # 如果找到足够长的文本序列，尝试解码
                            if (
                                len(text_bytes) >= 20 and consecutive_valid >= 5
                            ):  # 更严格的条件
                                try:
                                    decoded = text_bytes.decode(
                                        "utf-16le", errors="ignore"
                                    )
                                    # 清理解码结果
                                    cleaned = self._clean_unicode_text(decoded)
                                    if len(cleaned.strip()) > 5:
                                        text_parts.append(cleaned.strip())
                                except:
                                    pass

                            i = j
                        else:
                            i += 2  # Unicode是双字节，跳过2字节
                    else:
                        break
                except:
                    i += 2

            # 方法2: 使用正则表达式查找UTF-16LE模式
            # 查找中文字符的UTF-16LE字节模式
            chinese_pattern = rb"(?:[\x00-\x9f][\x4e-\x9f]){3,}"  # 至少3个连续中文字符
            for match in re.finditer(chinese_pattern, data):
                try:
                    decoded = match.group().decode("utf-16le", errors="ignore")
                    cleaned = self._clean_unicode_text(decoded)
                    if len(cleaned.strip()) > 3:
                        text_parts.append(cleaned.strip())
                except:
                    continue

            return "\n".join(text_parts) if text_parts else ""

        except Exception as e:
            logger.debug(f"查找Unicode文本失败: {e}")
            return ""

    def _clean_unicode_text(self, text: str) -> str:
        """清理Unicode文本"""
        if not text:
            return ""

        # 移除空字符和控制字符
        import re

        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)

        # 移除过多的空白字符
        cleaned = re.sub(r"\s+", " ", cleaned)

        # 移除明显的乱码模式
        if len(cleaned) > 10:
            # 检查是否有合理的字符分布
            printable_count = sum(1 for c in cleaned if c.isprintable())
            if printable_count / len(cleaned) < 0.7:
                return ""

        return cleaned.strip()

    def _find_ansi_text_in_stream(self, data: bytes) -> str:
        """在数据流中查找ANSI文本"""
        try:
            import re

            # 查找连续的可打印ASCII或中文GBK字符
            text_parts = []

            # 方法1: 查找ASCII文本
            ascii_pattern = rb"([\x20-\x7e]{6,})"  # 至少6个连续ASCII字符
            for match in re.finditer(ascii_pattern, data):
                try:
                    decoded = match.group(1).decode("ascii", errors="ignore")
                    if len(decoded.strip()) > 5:
                        # 过滤掉明显的二进制标识
                        if not any(
                            marker in decoded.lower()
                            for marker in [
                                "worddocument",
                                "summaryinformation",
                                "root entry",
                            ]
                        ):
                            text_parts.append(decoded.strip())
                except:
                    continue

            # 方法2: 查找可能的GBK编码中文
            # 使用滑动窗口查找中文字符
            i = 0
            while i < len(data) - 4:
                try:
                    # 尝试解码为GBK（中文编码）
                    chunk = data[i : i + 20]  # 取20字节的块
                    decoded = chunk.decode("gbk", errors="ignore")

                    # 检查是否包含中文字符
                    chinese_count = sum(
                        1 for char in decoded if "\u4e00" <= char <= "\u9fff"
                    )
                    if chinese_count > 2:  # 至少包含2个中文字符
                        # 扩展读取更多内容
                        extended_chunk = data[i : min(i + 100, len(data))]
                        extended_decoded = extended_chunk.decode("gbk", errors="ignore")
                        cleaned = "".join(
                            char
                            for char in extended_decoded
                            if char.isprintable() or "\u4e00" <= char <= "\u9fff"
                        )
                        if len(cleaned.strip()) > 5:
                            text_parts.append(cleaned.strip())
                        i += 20  # 跳过已处理的部分
                    else:
                        i += 1
                except:
                    i += 1

            return "\n".join(text_parts) if text_parts else ""

        except Exception as e:
            logger.debug(f"查找ANSI文本失败: {e}")
            return ""

    def _extract_tables_from_word_stream(self, data: bytes, ole) -> List[TableData]:
        """从Word流中提取表格信息"""
        try:
            # Word文档中的表格信息通常存储在特定的结构中
            # 这里实现一个简化的表格检测

            tables = []

            # 查找可能的表格标识符
            # Word表格通常有特定的字节模式

            # 简化实现：查找重复的文本模式，可能表示表格
            text_content = self._extract_text_from_word_stream(data)
            if text_content:
                potential_tables = self._detect_table_patterns(text_content)
                tables.extend(potential_tables)

            return tables

        except Exception as e:
            logger.debug(f"提取表格失败: {e}")
            return []

    def _detect_table_patterns(self, text: str) -> List[TableData]:
        """检测文本中的表格模式"""
        try:
            tables = []

            lines = text.split("\n")
            current_table_lines = []

            for line in lines:
                line = line.strip()
                if not line:
                    if current_table_lines and len(current_table_lines) >= 2:
                        # 可能是表格结束
                        table = self._create_table_from_lines(current_table_lines)
                        if table:
                            tables.append(table)
                    current_table_lines = []
                    continue

                # 检查是否像表格行（包含分隔符或对齐的内容）
                if self._looks_like_table_row(line):
                    current_table_lines.append(line)
                else:
                    if current_table_lines and len(current_table_lines) >= 2:
                        table = self._create_table_from_lines(current_table_lines)
                        if table:
                            tables.append(table)
                    current_table_lines = []

            # 处理最后的表格
            if current_table_lines and len(current_table_lines) >= 2:
                table = self._create_table_from_lines(current_table_lines)
                if table:
                    tables.append(table)

            return tables

        except Exception as e:
            logger.debug(f"检测表格模式失败: {e}")
            return []

    def _looks_like_table_row(self, line: str) -> bool:
        """判断一行文本是否像表格行"""
        # 检查是否包含常见的表格分隔符或格式
        separators = ["\t", "  ", " | ", "|", "：", ":"]

        # 至少包含一个分隔符
        if any(sep in line for sep in separators):
            # 检查分隔符数量，表格行通常有多个分隔符
            sep_count = sum(line.count(sep) for sep in separators)
            if sep_count >= 2:
                return True

        return False

    def _create_table_from_lines(self, lines: List[str]) -> Optional[TableData]:
        """从文本行创建表格数据"""
        try:
            if len(lines) < 2:
                return None

            # 简单的表格解析
            rows = []
            for line in lines:
                # 尝试分割行
                if "\t" in line:
                    cells = line.split("\t")
                elif "  " in line:  # 多个空格
                    cells = [cell.strip() for cell in line.split("  ") if cell.strip()]
                else:
                    # 尝试其他分隔符
                    for sep in ["|", "：", ":"]:
                        if sep in line:
                            cells = [
                                cell.strip() for cell in line.split(sep) if cell.strip()
                            ]
                            break
                    else:
                        continue  # 跳过无法解析的行

                if len(cells) >= 2:  # 至少2列才算表格
                    rows.append([cell.strip() for cell in cells])

            if len(rows) >= 2:  # 至少2行
                return TableData(
                    content=rows,
                    page_number=1,
                    position_x=0.0,
                    position_y=0.0,
                    width=100.0,
                    height=20.0 * len(rows),
                )

            return None

        except Exception as e:
            logger.debug(f"创建表格数据失败: {e}")
            return None

    def _extract_additional_ole_streams(
        self, ole, text_chunks: List, images: List, tables: List
    ):
        """提取OLE文档中的其他流"""
        try:
            # 列出所有可用的流
            streams = ole.listdir()

            for stream_path in streams:
                stream_name = (
                    "/".join(stream_path)
                    if isinstance(stream_path, list)
                    else str(stream_path)
                )

                try:
                    # 检查不同类型的流
                    if "table" in stream_name.lower():
                        # 可能是表格相关的流
                        self._extract_table_stream(ole, stream_path, tables)
                    elif any(
                        img_type in stream_name.lower()
                        for img_type in ["picture", "image", "pict", "oleobject"]
                    ):
                        # 可能是图片相关的流
                        self._extract_image_stream(ole, stream_path, images)
                    elif stream_name.lower() not in [
                        "worddocument",
                        "summaryinformation",
                        "documentsummaryinformation",
                        "compobj",
                    ]:
                        # 其他可能包含文本的流
                        self._extract_text_stream(ole, stream_path, text_chunks)

                except Exception as e:
                    logger.debug(f"处理流 {stream_name} 失败: {e}")
                    continue

        except Exception as e:
            logger.debug(f"提取额外OLE流失败: {e}")

    def _extract_table_stream(self, ole, stream_path, tables: List):
        """提取表格流"""
        try:
            stream = ole.open(stream_path)
            data = stream.read()
            stream.close()

            # 尝试从数据中提取表格信息
            # 这里可以添加更复杂的表格解析逻辑

        except Exception as e:
            logger.debug(f"提取表格流失败: {e}")

    def _extract_image_stream(self, ole, stream_path, images: List):
        """提取图片流"""
        try:
            stream = ole.open(stream_path)
            data = stream.read()
            stream.close()

            # 检查是否是有效的图片数据
            if len(data) > 100:  # 假设图片至少100字节
                # 可以在这里添加图片格式检测和处理
                image_data = ImageData(
                    image_data=data,
                    page_number=1,
                    position_x=0.0,
                    position_y=0.0,
                    width=100.0,
                    height=100.0,
                    image_format="unknown",
                )
                images.append(image_data)

        except Exception as e:
            logger.debug(f"提取图片流失败: {e}")

    def _extract_text_stream(self, ole, stream_path, text_chunks: List):
        """提取文本流"""
        try:
            stream = ole.open(stream_path)
            data = stream.read()
            stream.close()

            # 尝试从数据中提取文本
            text_content = self._extract_text_from_word_stream(data)
            if text_content and len(text_content.strip()) > 10:
                chunks = self._create_text_chunks_from_content(text_content)
                text_chunks.extend(chunks)

        except Exception as e:
            logger.debug(f"提取文本流失败: {e}")

    def _extract_doc_with_smart_encoding(
        self, file_path: str
    ) -> Optional[DocumentResult]:
        """使用智能编码检测提取DOC文件内容"""
        try:
            # 智能编码检测和尝试顺序
            detected_encoding = self._detect_file_encoding(file_path)

            # 构建编码尝试列表
            encodings_to_try = []

            # 优先使用检测到的编码
            if detected_encoding:
                encodings_to_try.append(detected_encoding)

            # 根据文件内容特征选择编码
            with open(file_path, "rb") as f:
                sample_data = f.read(2048)

            # 检查是否可能是UTF-8 BOM
            if sample_data.startswith(b"\xef\xbb\xbf"):
                encodings_to_try.insert(0, "utf-8-sig")

            # 中文编码优先级列表
            chinese_encodings = ["gbk", "gb18030", "utf-8", "utf-16", "big5", "gb2312"]

            # 添加中文编码（去重）
            for enc in chinese_encodings:
                if enc not in encodings_to_try:
                    encodings_to_try.append(enc)

            # 添加其他常见编码
            other_encodings = ["latin1", "cp1252", "iso-8859-1"]
            for enc in other_encodings:
                if enc not in encodings_to_try:
                    encodings_to_try.append(enc)

            for encoding in encodings_to_try:
                try:
                    # 尝试使用 docx2txt 的文本提取，但进行编码转换
                    with tempfile.NamedTemporaryFile(
                        suffix=".doc", delete=False
                    ) as temp_file:
                        import shutil

                        shutil.copy2(file_path, temp_file.name)

                        # 使用docx2txt提取
                        raw_text = docx2txt.process(temp_file.name)

                        if raw_text and raw_text.strip():
                            # 尝试修复可能的编码问题
                            try:
                                # 如果是乱码，尝试重新编码
                                if isinstance(raw_text, str):
                                    # 检查是否包含中文字符
                                    if self._contains_valid_chinese(raw_text):
                                        logger.info(
                                            f"成功提取DOC内容，编码: {encoding}"
                                        )
                                        text_chunks = (
                                            self._create_text_chunks_from_content(
                                                raw_text
                                            )
                                        )
                                        return DocumentResult(
                                            text_chunks=text_chunks,
                                            images=[],
                                            tables=[],
                                            formulas=[],
                                            total_pages=1,
                                            processing_status="completed",
                                        )
                                    elif not self._contains_chinese_garbled_text(
                                        raw_text
                                    ):
                                        # 如果没有中文但也没有乱码，可能是英文文档
                                        logger.info(
                                            f"成功提取DOC内容（非中文），编码: {encoding}"
                                        )
                                        text_chunks = (
                                            self._create_text_chunks_from_content(
                                                raw_text
                                            )
                                        )
                                        return DocumentResult(
                                            text_chunks=text_chunks,
                                            images=[],
                                            tables=[],
                                            formulas=[],
                                            total_pages=1,
                                            processing_status="completed",
                                        )
                            except Exception:
                                continue

                        os.unlink(temp_file.name)

                except Exception as e:
                    logger.debug(f"编码 {encoding} 尝试失败: {e}")
                    continue

            return None

        except Exception as e:
            logger.error(f"智能编码检测失败: {e}")
            return None

    def _contains_valid_chinese(self, text: str) -> bool:
        """检查文本是否包含有效的中文字符"""
        if not text:
            return False

        chinese_count = 0
        total_chars = len(text.strip())

        if total_chars == 0:
            return False

        for char in text:
            # 检查是否为中文字符（CJK统一汉字）
            if "\u4e00" <= char <= "\u9fff":
                chinese_count += 1

        # 如果中文字符占比超过5%，认为是中文文档
        return chinese_count > 0 and (chinese_count / total_chars) > 0.05

    def _contains_chinese_garbled_text(self, text: str) -> bool:
        """检测是否包含中文乱码"""
        if not text:
            return False

        # 严重乱码模式（确实是乱码的情况）
        severe_garbled_patterns = [
            "锘�",  # UTF-8 BOM 乱码
            "³¤",
            "¨®",
            "¦¤",
            "©´",  # GBK编码问题
            "?????",  # 连续问号
            "\ufffd",  # 替换字符
            "Root Entry",  # DOC文件结构标识
            "WordDocument",  # DOC内部结构
            "SummaryInformation",  # DOC元数据
            "DocumentSummaryInformation",  # DOC元数据
        ]

        # 检查严重乱码模式
        severe_garbled_count = 0
        for pattern in severe_garbled_patterns:
            if pattern in text:
                severe_garbled_count += text.count(pattern)

        # 如果有过多严重乱码，认为是乱码
        if severe_garbled_count > 3:
            return True

        # 可疑字符模式（可能是乱码，但需要更多证据）
        suspicious_patterns = [
            "绯荤粺",  # 系统
            "鏁版嵁",  # 数据
            "淇℃伅",  # 信息
            "鏂囧瓧",  # 文字
        ]

        # 只有在同时满足多个条件时才认为是乱码
        suspicious_count = sum(1 for pattern in suspicious_patterns if pattern in text)

        # 检查是否有过多的非可见字符
        non_printable_count = sum(
            1 for char in text if ord(char) < 32 and char not in ["\t", "\n", "\r"]
        )
        non_printable_ratio = non_printable_count / len(text) if len(text) > 0 else 0

        # 检查是否有过多的特殊字符（可能是二进制数据）
        special_chars = sum(
            1 for char in text if ord(char) > 127 and not ("\u4e00" <= char <= "\u9fff")
        )
        special_char_ratio = special_chars / len(text) if len(text) > 0 else 0

        # 检查连续的问号或替换字符
        consecutive_questions = text.count("???") + text.count("????")
        replacement_chars = text.count("\ufffd")

        # 综合判断是否为乱码
        # 需要同时满足多个条件才认为是乱码
        is_garbled = (
            # 条件1：有可疑模式且其他指标异常
            (
                suspicious_count >= 2
                and (non_printable_ratio > 0.05 or special_char_ratio > 0.2)
            )
            or
            # 条件2：非可见字符过多
            (non_printable_ratio > 0.15)
            or
            # 条件3：特殊字符过多
            (special_char_ratio > 0.4)
            or
            # 条件4：有连续的问号或替换字符
            (consecutive_questions > 2 or replacement_chars > 5)
        )

        return is_garbled

    def _contains_severe_garbled_chars(self, text: str) -> bool:
        """检测是否包含严重的乱码字符（用于编码验证）"""
        if not text:
            return False

        # 严重乱码标识
        severe_patterns = [
            "锘�",  # UTF-8 BOM 乱码
            "\ufffd",  # 替换字符
            "Root Entry",  # DOC文件结构
            "WordDocument",  # DOC内部结构
        ]

        for pattern in severe_patterns:
            if pattern in text:
                return True

        # 检查是否有过多的控制字符
        control_chars = sum(
            1 for char in text if ord(char) < 32 and char not in ["\t", "\n", "\r"]
        )
        if len(text) > 0 and control_chars / len(text) > 0.1:
            return True

        return False

    def _is_valid_extracted_text(self, text: str) -> bool:
        """验证提取的文本是否有效"""
        if not text or not text.strip():
            return False

        # 检查文本长度是否合理
        if len(text.strip()) < 10:
            return False

        # 检查是否有过多的乱码
        if self._contains_chinese_garbled_text(text):
            return False

        # 检查可读字符比例
        readable_chars = sum(
            1 for char in text if char.isprintable() or char in ["\t", "\n", "\r"]
        )
        if len(text) > 0 and readable_chars / len(text) < 0.8:
            return False

        return True

    def _detect_file_encoding(self, file_path: str) -> Optional[str]:
        """检测文件编码"""
        try:
            if not chardet:
                return None

            # 读取文件的前几KB来检测编码
            with open(file_path, "rb") as f:
                raw_data = f.read(16384)  # 增加到16KB以提高检测准确性

            result = chardet.detect(raw_data)
            if result and result.get("encoding"):
                encoding = result["encoding"].lower()
                confidence = result.get("confidence", 0)

                logger.info(f"检测到文件编码: {encoding} (置信度: {confidence:.2f})")

                # 对于低置信度的结果，进行额外验证
                if confidence < 0.7:
                    # 尝试验证编码是否正确
                    try:
                        test_content = raw_data[:1024].decode(encoding, errors="strict")
                        # 如果能够正确解码，且包含有意义的字符，则接受
                        if len(
                            test_content.strip()
                        ) > 10 and not self._contains_severe_garbled_chars(
                            test_content
                        ):
                            logger.info(f"验证通过，接受编码: {encoding}")
                        else:
                            logger.info(f"验证失败，拒绝编码: {encoding}")
                            return None
                    except:
                        logger.info(f"编码验证失败: {encoding}")
                        return None

                # 对一些常见编码进行映射
                encoding_map = {
                    "gb2312": "gbk",  # gb2312是gbk的子集
                    "iso-8859-1": "latin1",
                    "windows-1252": "cp1252",
                    "ascii": "utf-8",  # ASCII兼容UTF-8
                }

                return encoding_map.get(encoding, encoding)

        except Exception as e:
            logger.debug(f"编码检测失败: {e}")

        return None

    def _process_as_text_fallback(self, file_path: str) -> DocumentResult:
        """备用方案：将文件作为纯文本处理"""
        try:
            logger.info(f"使用文本备用方案处理文件: {file_path}")

            # 首先尝试自动检测编码
            detected_encoding = self._detect_file_encoding(file_path)

            # 构建编码尝试列表（优先使用检测到的编码）
            encodings = []
            if detected_encoding:
                encodings.append(detected_encoding)

            # 检查文件特征
            with open(file_path, "rb") as f:
                file_header = f.read(2048)

            # 检查UTF-8 BOM
            if file_header.startswith(b"\xef\xbb\xbf"):
                if "utf-8-sig" not in encodings:
                    encodings.insert(0, "utf-8-sig")

            # 添加中文常用编码（根据常见程度排序）
            chinese_encodings = ["gbk", "gb18030", "utf-8", "utf-16", "big5", "gb2312"]
            for enc in chinese_encodings:
                if enc not in encodings:
                    encodings.append(enc)

            # 添加其他编码
            other_encodings = ["latin1", "cp1252", "iso-8859-1"]
            for enc in other_encodings:
                if enc not in encodings:
                    encodings.append(enc)

            text_content = None
            best_content = None
            best_encoding = None

            for encoding in encodings:
                try:
                    with open(file_path, "r", encoding=encoding, errors="ignore") as f:
                        content = f.read()
                        if content and content.strip():
                            # 验证读取的内容质量
                            if self._is_valid_extracted_text(content):
                                text_content = content
                                logger.info(f"成功使用 {encoding} 编码读取文件")
                                break
                            elif not self._contains_chinese_garbled_text(content):
                                # 如果没有明显乱码，也可以接受
                                if not best_content or len(content.strip()) > len(
                                    best_content.strip()
                                ):
                                    best_content = content
                                    best_encoding = encoding
                except Exception as e:
                    logger.debug(f"使用编码 {encoding} 读取失败: {e}")
                    continue

            # 如果没有找到完美的内容，使用最佳备选
            if not text_content and best_content:
                text_content = best_content
                logger.info(f"使用备选编码 {best_encoding} 读取文件")

            if not text_content or not text_content.strip():
                # 如果仍然无法读取，尝试二进制模式并忽略非文本字符
                try:
                    with open(file_path, "rb") as f:
                        raw_content = f.read()
                        # 提取可打印字符
                        text_content = "".join(
                            chr(b)
                            for b in raw_content
                            if 32 <= b <= 126 or b in [9, 10, 13]
                        )
                        if text_content.strip():
                            logger.info("成功从二进制文件中提取文本内容")
                        else:
                            text_content = "无法从文件中提取可读文本内容"
                except Exception as e:
                    logger.error(f"二进制读取也失败: {e}")
                    text_content = "文件处理失败，无法提取内容"

            # 清理和处理文本内容
            text_content = self._clean_extracted_text(text_content)

            # 如果清理后内容过短或仍有问题，尝试使用专门的DOC清理
            if not text_content or len(text_content.strip()) < 50:
                text_content = self._extract_doc_text_advanced(file_path)

            # 将文本分割成块
            text_chunks = self._create_text_chunks_from_content(text_content)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=[],
                tables=[],
                formulas=[],
                total_pages=1,
                processing_status="completed_with_fallback",
            )

            logger.info(f"备用方案成功处理文件，提取了 {len(text_chunks)} 个文本块")
            return result

        except Exception as e:
            logger.error(f"备用文本处理方案失败: {e}")
            # 最后的备用方案：返回一个包含错误信息的结果
            error_chunk = TextChunk(
                content=f"文档处理失败：{str(e)}。文件可能已损坏或格式不受支持。",
                page_number=1,
                paragraph_index=0,
                position_x=0.0,
                position_y=0.0,
            )

            return DocumentResult(
                text_chunks=[error_chunk],
                images=[],
                tables=[],
                formulas=[],
                total_pages=1,
                processing_status="failed",
                error_message=str(e),
            )

    def _extract_doc_text_advanced(self, file_path: str) -> str:
        """高级DOC文本提取方法"""
        try:
            logger.info(f"尝试高级DOC文本提取: {file_path}")

            # 方法1: 尝试使用不同的docx2txt选项
            try:
                import docx2txt

                # 有时docx2txt可能提取到不同的内容
                text = docx2txt.process(file_path)
                if text:
                    # 进行高级清理
                    cleaned = self._advanced_text_cleaning(text)
                    if cleaned and len(cleaned.strip()) > 50:
                        logger.info("docx2txt高级提取成功")
                        return cleaned
            except Exception as e:
                logger.debug(f"docx2txt高级提取失败: {e}")

            # 方法2: 直接二进制分析
            try:
                return self._extract_text_from_binary(file_path)
            except Exception as e:
                logger.debug(f"二进制分析提取失败: {e}")

            # 方法3: 尝试作为RTF文件处理
            try:
                return self._try_as_rtf(file_path)
            except Exception as e:
                logger.debug(f"RTF方式处理失败: {e}")

            return "无法提取有效文本内容"

        except Exception as e:
            logger.error(f"高级DOC文本提取失败: {e}")
            return "高级提取失败"

    def _advanced_text_cleaning(self, text: str) -> str:
        """高级文本清理"""
        if not text:
            return ""

        import re

        # 移除常见的DOC文件结构标识
        doc_markers = [
            r"Root Entry.*?(?=\n|$)",
            r"WordDocument.*?(?=\n|$)",
            r"SummaryInformation.*?(?=\n|$)",
            r"DocumentSummaryInformation.*?(?=\n|$)",
            r"1Table.*?(?=\n|$)",
            r"Data.*?(?=\n|$)",
            r"ObjectPool.*?(?=\n|$)",
            r"CompObj.*?(?=\n|$)",
            r"Ole.*?(?=\n|$)",
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]",  # 控制字符
        ]

        for pattern in doc_markers:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.MULTILINE)

        # 移除过长的特殊字符序列
        text = re.sub(
            r'[^\w\s\u4e00-\u9fff\u3000-\u303f\uff00-\uffef.,!?;:()"\'-]{3,}', " ", text
        )

        # 清理多余的空白字符
        text = re.sub(r"\s+", " ", text)
        text = text.strip()

        # 尝试找到可能的文本内容
        lines = text.split("\n")
        cleaned_lines = []

        for line in lines:
            line = line.strip()
            if len(line) < 2:
                continue

            # 跳过可能是元数据或结构信息的行
            if any(
                marker in line.lower()
                for marker in ["root entry", "worddocument", "summaryinfo"]
            ):
                continue

            # 保留包含合理字符的行
            normal_chars = sum(
                1
                for c in line
                if c.isalnum() or c in ".,!?;:()\"'-\u4e00-\u9fff\u3000-\u303f"
            )
            if len(line) > 0 and normal_chars / len(line) > 0.6:
                cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def _extract_text_from_binary(self, file_path: str) -> str:
        """从二进制文件中提取文本"""
        try:
            with open(file_path, "rb") as f:
                content = f.read()

            # 查找文本段落 - DOC文件中文本通常以特定模式存储
            import re

            # 尝试提取可打印的ASCII和中文字符序列
            text_parts = []

            # 使用滑动窗口方法提取可能的文本
            # 查找ASCII可打印字符序列
            ascii_pattern = rb"([\x20-\x7e]{8,})"  # 至少8个连续ASCII字符
            for match in re.finditer(ascii_pattern, content):
                try:
                    decoded = match.group(1).decode("ascii", errors="ignore")
                    if len(decoded.strip()) > 5:
                        # 检查是否是有意义的文本而不是乱码
                        if not any(
                            marker in decoded.lower()
                            for marker in ["root entry", "worddocument", "summaryinfo"]
                        ):
                            text_parts.append(decoded.strip())
                except:
                    continue

            # 查找可能的中文字符（GBK编码通常是双字节）
            # GBK编码范围：A1A1-FEFE
            pos = 0
            while pos < len(content) - 20:  # 确保有足够的字节
                try:
                    # 尝试解码连续的字节序列为GBK
                    for chunk_size in [20, 50, 100]:
                        if pos + chunk_size <= len(content):
                            chunk = content[pos : pos + chunk_size]
                            try:
                                decoded = chunk.decode("gbk", errors="ignore")
                                # 检查是否包含中文字符
                                if any(
                                    "\u4e00" <= char <= "\u9fff" for char in decoded
                                ):
                                    # 进一步清理和验证
                                    cleaned = "".join(
                                        char
                                        for char in decoded
                                        if char.isprintable()
                                        or "\u4e00" <= char <= "\u9fff"
                                    )
                                    if len(cleaned.strip()) > 10:
                                        text_parts.append(cleaned.strip())
                                        break
                            except:
                                continue
                    pos += 10  # 移动窗口
                except:
                    pos += 10

            if text_parts:
                combined_text = "\n".join(text_parts)
                return self._advanced_text_cleaning(combined_text)

            return ""

        except Exception as e:
            logger.debug(f"二进制文本提取失败: {e}")
            return ""

    def _try_as_rtf(self, file_path: str) -> str:
        """尝试作为RTF文件处理"""
        try:
            # 有些DOC文件实际上是RTF格式
            from striprtf.striprtf import rtf_to_text

            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            # 检查是否可能是RTF格式
            if "\\rtf" in content.lower():
                text = rtf_to_text(content)
                if text and len(text.strip()) > 10:
                    return self._advanced_text_cleaning(text)

            return ""

        except Exception as e:
            logger.debug(f"RTF处理失败: {e}")
            return ""

    def _clean_extracted_text(self, text: str) -> str:
        """清理提取的文本内容"""
        if not text:
            return "文档内容为空"

        # 首先尝试高级清理
        cleaned = self._advanced_text_cleaning(text)
        if cleaned and len(cleaned.strip()) > 20:
            return cleaned

        # 如果高级清理结果不理想，使用基础清理
        import re

        # 移除DOC文件特有的二进制标识
        binary_markers = [
            r"Root Entry.*?(?=\w|$)",
            r"WordDocument.*?(?=\w|$)",
            r"SummaryInformation.*?(?=\w|$)",
            r"DocumentSummaryInformation.*?(?=\w|$)",
            r"1Table.*?(?=\w|$)",
            r"Data.*?(?=\w|$)",
            r"CompObj.*?(?=\w|$)",
            r"Ole.*?(?=\w|$)",
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]+",  # 控制字符
            r"Oh\+\'.*?(?=\w|$)",  # DOC特有标识
            r"[!-/:-@\[-`{-~]{10,}",  # 长串特殊字符
        ]

        for pattern in binary_markers:
            text = re.sub(pattern, " ", text, flags=re.IGNORECASE | re.MULTILINE)

        # 移除过多的空白字符
        import re

        # 移除控制字符（除了常用的换行符、制表符）
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)

        # 压缩多个空白字符
        text = re.sub(r"\s+", " ", text)

        # 移除过多的换行符
        text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)

        return text.strip()
