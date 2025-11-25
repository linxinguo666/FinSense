"""
PowerPoint 文档处理器
使用 python-pptx 处理 PowerPoint 文档，提取文本、图片、表格等内容
"""

import logging
from pathlib import Path
from typing import Any, List

try:
    from pptx import Presentation
    from pptx.presentation import Presentation as PresentationType
except ImportError:
    Presentation = None
    PresentationType = None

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


class PPTXProcessor(DocumentProcessor):
    """PowerPoint 文档处理器，使用 python-pptx 处理 PowerPoint 文档"""

    supported_extensions = [".pptx", ".ppt"]

    def __init__(self):
        if Presentation is None:
            logger.warning("python-pptx 未安装，PowerPoint 处理功能不可用")
            self.available = False
        else:
            self.available = True

    def can_process(self, file_path: str) -> bool:
        """检查是否可以处理指定文件类型"""
        if not self.available:
            return False

        file_extension = Path(file_path).suffix.lower()
        # 注意：python-pptx 只支持 .pptx，不支持旧的 .ppt 格式
        return file_extension == ".pptx"

    def process_document(self, file_path: str) -> DocumentResult:
        """处理 PowerPoint 文档并提取所有内容"""
        if not self.available:
            raise ProcessingFailedError("python-pptx 未安装，无法处理 PowerPoint 文件")

        try:
            logger.info(f"开始处理 PowerPoint 文档: {file_path}")

            # 打开 PowerPoint 文档
            presentation = Presentation(file_path)

            # 提取各种内容
            text_chunks = self.extract_text_chunks(presentation)
            images = self.extract_images(presentation)
            tables = self.extract_tables(presentation)
            formulas = self.extract_formulas(presentation)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=len(presentation.slides),
                processing_status="completed",
            )

            logger.info(
                f"成功处理 PowerPoint 文档，提取了 {len(text_chunks)} 个文本块，"
                f"{len(images)} 个图片，{len(tables)} 个表格，共 {len(presentation.slides)} 张幻灯片"
            )
            return result

        except Exception as e:
            logger.error(f"处理 PowerPoint 文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"PowerPoint 处理失败: {e}")

    def extract_text_chunks(self, presentation: PresentationType) -> List[TextChunk]:
        """从 PowerPoint 文档中提取文本块"""
        chunks = []

        for slide_index, slide in enumerate(presentation.slides):
            paragraph_index = 0

            # 遍历幻灯片中的所有形状
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    chunk = TextChunk(
                        content=shape.text.strip(),
                        page_number=slide_index + 1,  # 幻灯片作为页面
                        paragraph_index=paragraph_index,
                        position_x=float(shape.left) if hasattr(shape, "left") else 0.0,
                        position_y=float(shape.top) if hasattr(shape, "top") else 0.0,
                    )
                    chunks.append(chunk)
                    paragraph_index += 1

        return chunks

    def extract_images(self, presentation: PresentationType) -> List[ImageData]:
        """从 PowerPoint 文档中提取图片"""
        images = []

        for slide_index, slide in enumerate(presentation.slides):
            for shape in slide.shapes:
                # 检查是否是图片形状
                if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE
                    try:
                        image_data = ImageData(
                            image_path="",  # 需要实际保存图片后填入路径
                            page_number=slide_index + 1,
                            position_x=float(shape.left),
                            position_y=float(shape.top),
                            width=float(shape.width),
                            height=float(shape.height),
                            ocr_text=None,  # 可以集成 OCR 功能
                        )
                        images.append(image_data)
                    except Exception as e:
                        logger.warning(f"提取图片失败 (幻灯片 {slide_index + 1}): {e}")
                        continue

        return images

    def extract_tables(self, presentation: PresentationType) -> List[TableData]:
        """从 PowerPoint 文档中提取表格"""
        tables = []

        for slide_index, slide in enumerate(presentation.slides):
            for shape in slide.shapes:
                # 检查是否是表格形状
                if hasattr(shape, "table"):
                    try:
                        table = shape.table

                        # 提取表格数据
                        table_data = []
                        for row in table.rows:
                            row_data = []
                            for cell in row.cells:
                                row_data.append(cell.text.strip())
                            table_data.append(row_data)

                        # 将表格转换为文本表示
                        table_text = ""
                        for row in table_data:
                            table_text += " | ".join(row) + "\n"

                        table_obj = TableData(
                            page_number=slide_index + 1,
                            position_x=float(shape.left),
                            position_y=float(shape.top),
                            table_data={
                                "rows": table_data,
                                "row_count": len(table.rows),
                                "column_count": len(table.columns),
                            },
                            table_text=table_text.strip(),
                        )
                        tables.append(table_obj)

                    except Exception as e:
                        logger.warning(f"提取表格失败 (幻灯片 {slide_index + 1}): {e}")
                        continue

        return tables

    def extract_formulas(self, presentation: PresentationType) -> List[FormulaData]:
        """从 PowerPoint 文档中提取数学公式"""
        formulas = []

        # PowerPoint 中的公式通常以 MathML 或其他格式存储
        # 这里提供基础框架，可以扩展支持公式提取
        for slide_index, slide in enumerate(presentation.slides):
            for shape in slide.shapes:
                # 检查是否包含数学公式
                # 这需要更深入的 PowerPoint 结构分析
                pass

        return formulas
