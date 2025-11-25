"""
Excel 文档处理器
使用 openpyxl 处理 Excel 文档，提取表格数据
"""

import logging
from pathlib import Path
from typing import Any, List

try:
    from openpyxl import load_workbook
    from openpyxl.workbook import Workbook
except ImportError:
    load_workbook = None
    Workbook = None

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


class ExcelProcessor(DocumentProcessor):
    """Excel 文档处理器，使用 openpyxl 处理 Excel 文件"""

    supported_extensions = [".xlsx", ".xls"]

    def __init__(self):
        if load_workbook is None:
            logger.warning("openpyxl 未安装，Excel 处理功能不可用")
            self.available = False
        else:
            self.available = True

    def can_process(self, file_path: str) -> bool:
        """检查是否可以处理指定文件类型"""
        if not self.available:
            return False

        file_extension = Path(file_path).suffix.lower()
        # 注意：openpyxl 主要支持 .xlsx，对 .xls 支持有限
        return file_extension == ".xlsx"

    def process_document(self, file_path: str) -> DocumentResult:
        """处理 Excel 文档并提取所有内容"""
        if not self.available:
            raise ProcessingFailedError("openpyxl 未安装，无法处理 Excel 文件")

        try:
            logger.info(f"开始处理 Excel 文档: {file_path}")

            # 打开 Excel 文档
            workbook = load_workbook(file_path, data_only=True)

            # 提取各种内容
            text_chunks = self.extract_text_chunks(workbook)
            images = self.extract_images(workbook)
            tables = self.extract_tables(workbook)
            formulas = self.extract_formulas(workbook)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=len(workbook.worksheets),
                processing_status="completed",
            )

            logger.info(
                f"成功处理 Excel 文档，提取了 {len(text_chunks)} 个文本块，"
                f"{len(tables)} 个表格，共 {len(workbook.worksheets)} 个工作表"
            )
            return result

        except Exception as e:
            logger.error(f"处理 Excel 文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"Excel 处理失败: {e}")

    def extract_text_chunks(self, workbook: Any) -> List[TextChunk]:
        """从 Excel 文档中提取文本块"""
        chunks = []

        for sheet_index, worksheet in enumerate(workbook.worksheets):
            paragraph_index = 0

            # 遍历所有有数据的单元格
            for row in worksheet.iter_rows(values_only=True):
                row_text = []
                for cell_value in row:
                    if cell_value is not None:
                        row_text.append(str(cell_value))

                if row_text:  # 如果行中有数据
                    text_content = " | ".join(row_text)
                    chunk = TextChunk(
                        content=text_content,
                        page_number=sheet_index + 1,  # 工作表作为页面
                        paragraph_index=paragraph_index,
                        position_x=0.0,
                        position_y=float(paragraph_index * 20),
                    )
                    chunks.append(chunk)
                    paragraph_index += 1

        return chunks

    def extract_images(self, workbook: Any) -> List[ImageData]:
        """从 Excel 文档中提取图片"""
        images = []

        # Excel 图片提取比较复杂，这里提供基础框架
        for sheet_index, worksheet in enumerate(workbook.worksheets):
            # 检查工作表中的图片
            if hasattr(worksheet, "_images"):
                for img in worksheet._images:
                    try:
                        image_data = ImageData(
                            image_path="",  # 需要实际保存图片后填入路径
                            page_number=sheet_index + 1,
                            position_x=0.0,
                            position_y=0.0,
                            width=0.0,
                            height=0.0,
                            ocr_text=None,
                        )
                        images.append(image_data)
                    except Exception as e:
                        logger.warning(f"提取图片失败: {e}")
                        continue

        return images

    def extract_tables(self, workbook: Any) -> List[TableData]:
        """从 Excel 文档中提取表格"""
        tables = []

        for sheet_index, worksheet in enumerate(workbook.worksheets):
            try:
                # 获取工作表的数据范围
                if worksheet.max_row > 0 and worksheet.max_column > 0:
                    # 提取所有数据
                    table_data = []
                    for row in worksheet.iter_rows(values_only=True):
                        row_data = []
                        for cell_value in row:
                            row_data.append(
                                str(cell_value) if cell_value is not None else ""
                            )
                        table_data.append(row_data)

                    # 过滤空行
                    table_data = [
                        row for row in table_data if any(cell.strip() for cell in row)
                    ]

                    if table_data:  # 如果有数据
                        # 将表格转换为文本表示
                        table_text = ""
                        for row in table_data:
                            table_text += " | ".join(row) + "\n"

                        table_obj = TableData(
                            page_number=sheet_index + 1,
                            position_x=0.0,
                            position_y=0.0,
                            table_data={
                                "sheet_name": worksheet.title,
                                "rows": table_data,
                                "max_row": worksheet.max_row,
                                "max_column": worksheet.max_column,
                            },
                            table_text=table_text.strip(),
                        )
                        tables.append(table_obj)

            except Exception as e:
                logger.warning(f"提取表格失败 (工作表 {worksheet.title}): {e}")
                continue

        return tables

    def extract_formulas(self, workbook: Any) -> List[FormulaData]:
        """从 Excel 文档中提取公式"""
        formulas = []

        # 重新加载工作簿以获取公式（而不是计算结果）
        try:
            formula_workbook = load_workbook(workbook.path, data_only=False)

            for sheet_index, worksheet in enumerate(formula_workbook.worksheets):
                for row in worksheet.iter_rows():
                    for cell in row:
                        if cell.data_type == "f":  # 公式单元格
                            try:
                                formula_obj = FormulaData(
                                    page_number=sheet_index + 1,
                                    position_x=float(cell.column),
                                    position_y=float(cell.row),
                                    latex_content=cell.value,  # Excel 公式
                                    text_description=f"单元格 {cell.coordinate}: {cell.value}",
                                )
                                formulas.append(formula_obj)
                            except Exception as e:
                                logger.warning(f"提取公式失败 ({cell.coordinate}): {e}")
                                continue

        except Exception as e:
            logger.warning(f"提取公式失败: {e}")

        return formulas
