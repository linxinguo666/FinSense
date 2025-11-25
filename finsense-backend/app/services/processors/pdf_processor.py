"""
PDF 文档处理器
使用 PyMuPDF (fitz) 处理 PDF 文档，提取文本、图片、表格等内容
"""

import io
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from PIL import Image
except ImportError:
    Image = None

import uuid
from datetime import datetime

from ..document_processor import (
    DocumentProcessor,
    DocumentResult,
    FormulaData,
    ChartData,
    ImageData,
    ProcessingFailedError,
    TableData,
    TextChunk,
)
from ..formula_processor import FormulaProcessor, get_formula_processor
from ..image_processor import ImageProcessor, get_image_processor
from ..ocr_service import OCRService, get_ocr_service
from ..table_processor import TableProcessor, get_table_processor
from ..chart_detector import get_chart_detector

logger = logging.getLogger(__name__)


class PDFProcessor(DocumentProcessor):
    """PDF 文档处理器，使用 PyMuPDF 处理 PDF 文件"""

    supported_extensions = [".pdf"]

    def __init__(
        self,
        storage_path: str = "uploads/images",
        image_processor: ImageProcessor = None,
        ocr_service: OCRService = None,
        table_processor: TableProcessor = None,
        formula_processor: FormulaProcessor = None,
    ):
        if fitz is None:
            logger.warning("PyMuPDF (fitz) 未安装，PDF 处理功能不可用")
            self.available = False
        else:
            self.available = True

        # 图片存储路径
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # 图片处理和OCR服务
        self.image_processor = image_processor or get_image_processor()
        self.ocr_service = ocr_service or get_ocr_service()

        # 表格和公式处理服务
        self.table_processor = table_processor or get_table_processor()
        self.formula_processor = formula_processor or get_formula_processor()
        self.chart_detector = get_chart_detector()

        # 性能/效果权衡参数
        # 每个文档最多进行视觉理解分析的图片数量，避免过高延迟与费用
        self.max_images_to_analyze = 30  # 提升分析上限，增强召回
        # 触发视觉理解分析的最小像素面积（过滤太小的无意义图片）
        self.min_analysis_area = 6400  # ~70x70
        # 触发视觉理解分析的最小边长（进一步过滤极端细长或微小元素）
        self.min_dimension_for_analysis = 60
        # CV检测置信度阈值：只有高于此阈值才调用视觉API（优化性能）
        self.cv_confidence_threshold = 0.5  # 略降阈值，提升召回
        # 缓存本次处理提取到的图表
        self._last_extracted_charts: List[ChartData] = []

    def can_process(self, file_path: str) -> bool:
        """检查是否可以处理指定文件类型"""
        if not self.available:
            return False

        file_extension = Path(file_path).suffix.lower()
        return file_extension in self.supported_extensions

    def process_document(self, file_path: str) -> DocumentResult:
        """处理 PDF 文档并提取所有内容"""
        if not self.available:
            raise ProcessingFailedError("PyMuPDF 未安装，无法处理 PDF 文件")

        doc = None
        try:
            logger.info(f"开始处理 PDF 文档: {file_path}")

            # 打开 PDF 文档
            doc = fitz.open(file_path)
            total_pages = len(doc)

            # 提取各种内容
            text_chunks = self.extract_text_chunks(doc)
            images = self.extract_images(doc, file_path)
            charts = getattr(self, "_last_extracted_charts", []) or []
            # 为图表匹配关联标题
            try:
                if charts:
                    self._associate_chart_titles(doc, charts)
            except Exception as e:
                logger.debug(f"Associate chart titles failed: {e}")
            tables = self.extract_tables(doc)
            formulas = self.extract_formulas(doc)

            result = DocumentResult(
                text_chunks=text_chunks,
                images=images,
                tables=tables,
                formulas=formulas,
                total_pages=total_pages,
                processing_status="completed",
                charts=charts,
            )

            logger.info(
                f"成功处理 PDF 文档，提取了 {len(text_chunks)} 个文本块，"
                f"{len(images)} 个图片，{len(tables)} 个表格，{len(formulas)} 个公式"
            )
            return result

        except Exception as e:
            logger.error(f"处理 PDF 文档失败 {file_path}: {e}")
            raise ProcessingFailedError(f"PDF 处理失败: {e}")
        finally:
            if doc:
                doc.close()

    def extract_text_chunks(self, doc: Any) -> List[TextChunk]:
        """从 PDF 文档中提取文本块，保持格式结构"""
        chunks = []

        for page_num in range(len(doc)):
            page = doc[page_num]

            # 获取文本块，保持格式信息
            text_dict = page.get_text("dict")

            paragraph_index = 0
            for block in text_dict["blocks"]:
                if "lines" in block:  # 文本块
                    block_text = ""
                    block_bbox = block["bbox"]

                    # 保持行和段落结构
                    for line in block["lines"]:
                        line_text = ""
                        for span in line["spans"]:
                            text = span["text"]
                            # 保持字体和格式信息
                            if text.strip():
                                line_text += text

                        if line_text.strip():
                            block_text += line_text + "\n"

                    block_text = block_text.strip()
                    if block_text and len(block_text) > 3:  # 跳过过短的文本块
                        chunk = TextChunk(
                            content=block_text,
                            page_number=page_num + 1,
                            paragraph_index=paragraph_index,
                            position_x=float(block_bbox[0]),
                            position_y=float(block_bbox[1]),
                        )
                        chunks.append(chunk)
                        paragraph_index += 1

        # 合并相邻的小文本块
        merged_chunks = self._merge_adjacent_chunks(chunks)
        return merged_chunks

    def _merge_adjacent_chunks(self, chunks: List[TextChunk]) -> List[TextChunk]:
        """合并相邻的小文本块以提高检索效果"""
        if not chunks:
            return chunks

        merged = []
        current_chunk = chunks[0]

        for next_chunk in chunks[1:]:
            # 如果是同一页且位置相近的小文本块，则合并
            if (
                current_chunk.page_number == next_chunk.page_number
                and len(current_chunk.content) < 200
                and len(next_chunk.content) < 200
                and abs(current_chunk.position_y - next_chunk.position_y) < 50
            ):

                current_chunk.content += "\n" + next_chunk.content
            else:
                merged.append(current_chunk)
                current_chunk = next_chunk

        merged.append(current_chunk)
        return merged

    def extract_images(self, doc: Any, source_file: str) -> List[ImageData]:
        """从 PDF 文档中提取图片并裁切保存"""
        images = []
        source_name = Path(source_file).stem

        # 控制本次文档中进行视觉理解分析的图片数量
        analyzed_images_count = 0

        for page_num in range(len(doc)):
            page = doc[page_num]
            image_list = page.get_images(full=True)

            for img_index, img in enumerate(image_list):
                pix = None
                try:
                    # 获取图片信息
                    xref = img[0]

                    # 检查图片引用是否有效
                    if xref <= 0:
                        logger.warning(
                            f"跳过无效图片引用 (页面 {page_num + 1}, 图片 {img_index}): xref={xref}"
                        )
                        continue

                    try:
                        pix = fitz.Pixmap(doc, xref)
                    except Exception as e:
                        logger.warning(
                            f"创建Pixmap失败 (页面 {page_num + 1}, 图片 {img_index}): {e}"
                        )
                        continue

                    # 使用辅助方法检查图片数据是否有效
                    if not self._is_valid_image_data(pix):
                        logger.warning(
                            f"跳过无效图片数据 (页面 {page_num + 1}, 图片 {img_index}): "
                            f"尺寸={pix.width if pix else 0}x{pix.height if pix else 0}, "
                            f"通道={pix.n if pix else 0}, alpha={pix.alpha if pix else 0}"
                        )
                        if pix:
                            pix = None
                        continue

                    # 转换为 PIL Image 进行处理
                    pil_img = None
                    try:
                        # 更好地处理不同图片格式和颜色空间
                        if pix.n - pix.alpha == 4:  # CMYK 颜色空间
                            # 转换CMYK到RGB
                            img_data = pix.tobytes("ppm")
                            if len(img_data) == 0:
                                logger.warning(
                                    f"CMYK图片数据为空 (页面 {page_num + 1}, 图片 {img_index})"
                                )
                                continue
                            pil_img = Image.open(io.BytesIO(img_data))
                        elif pix.n == 4 or (pix.n == 2 and pix.alpha):  # RGBA 或 LA
                            # 处理有alpha通道的图片，使用多种fallback策略
                            pil_img = None
                            success = False

                            # 计算期望的数据大小
                            expected_size = pix.width * pix.height * pix.n

                            # 策略1: 直接从原始数据处理
                            try:
                                img_data = pix.tobytes()

                                # 验证数据完整性
                                if len(img_data) == 0:
                                    logger.debug(
                                        f"RGBA/LA图片数据为空 (页面 {page_num + 1}, 图片 {img_index})"
                                    )
                                    raise ValueError("图片数据为空")

                                if len(img_data) < expected_size:
                                    logger.debug(
                                        f"图片数据不完整 (页面 {page_num + 1}, 图片 {img_index}): "
                                        f"期望{expected_size}字节，实际{len(img_data)}字节"
                                    )
                                    raise ValueError("图片数据不完整")

                                # 从原始字节数据创建PIL图片
                                if pix.n == 4:  # RGBA
                                    pil_img = Image.frombytes(
                                        "RGBA", [pix.width, pix.height], img_data
                                    )
                                elif pix.n == 2 and pix.alpha:  # LA (灰度+alpha)
                                    pil_img = Image.frombytes(
                                        "LA", [pix.width, pix.height], img_data
                                    )
                                else:
                                    raise ValueError(
                                        f"不支持的alpha格式: n={pix.n}, alpha={pix.alpha}"
                                    )

                                success = True
                                logger.debug(
                                    f"原始数据处理成功 (页面 {page_num + 1}, 图片 {img_index}): "
                                    f"模式={pil_img.mode}, 尺寸={pil_img.size}"
                                )

                            except Exception as raw_error:
                                logger.debug(
                                    f"原始数据处理失败 (页面 {page_num + 1}, 图片 {img_index}): {raw_error}"
                                )

                            # 策略2: 尝试删除alpha通道后用PNG格式
                            if not success:
                                try:
                                    img_data = pix.tobytes("png")
                                    if len(img_data) > 0:
                                        pil_img = Image.open(io.BytesIO(img_data))
                                        success = True
                                        logger.debug(
                                            f"PNG格式处理成功 (页面 {page_num + 1}, 图片 {img_index}): "
                                            f"模式={pil_img.mode}"
                                        )
                                except Exception as png_error:
                                    logger.debug(
                                        f"PNG格式处理失败 (页面 {page_num + 1}, 图片 {img_index}): {png_error}"
                                    )

                            # 策略3: 强制转换为RGB然后用PPM格式
                            if not success:
                                try:
                                    # 尝试获取不带alpha的数据
                                    rgb_pix = fitz.Pixmap(fitz.csRGB, pix)
                                    img_data = rgb_pix.tobytes("ppm")
                                    rgb_pix = None  # 释放内存

                                    if len(img_data) > 0:
                                        pil_img = Image.open(io.BytesIO(img_data))
                                        success = True
                                        logger.debug(
                                            f"RGB转换处理成功 (页面 {page_num + 1}, 图片 {img_index}): "
                                            f"移除alpha通道"
                                        )
                                except Exception as rgb_error:
                                    logger.debug(
                                        f"RGB转换处理失败 (页面 {page_num + 1}, 图片 {img_index}): {rgb_error}"
                                    )

                            # 策略4: 最后尝试原始PPM（可能失败但worth trying）
                            if not success:
                                try:
                                    img_data = pix.tobytes("ppm")
                                    if len(img_data) > 0:
                                        pil_img = Image.open(io.BytesIO(img_data))
                                        success = True
                                        logger.debug(
                                            f"PPM降级处理成功 (页面 {page_num + 1}, 图片 {img_index})"
                                        )
                                except Exception as ppm_error:
                                    logger.debug(
                                        f"PPM降级处理失败 (页面 {page_num + 1}, 图片 {img_index}): {ppm_error}"
                                    )

                            # 如果所有策略都失败，记录并跳过
                            if not success:
                                logger.warning(
                                    f"Alpha图片所有处理策略均失败，跳过 (页面 {page_num + 1}, 图片 {img_index}): "
                                    f"尺寸={pix.width}x{pix.height}, 通道数={pix.n}, alpha={pix.alpha}"
                                )
                                continue
                        else:  # RGB 或灰度（无alpha）
                            # 处理无alpha通道的图片，使用多种策略确保成功率
                            pil_img = None
                            success = False

                            # 计算期望的通道数和数据大小
                            expected_channels = pix.n - pix.alpha
                            expected_size = pix.width * pix.height * expected_channels

                            # 策略1: 尝试作为压缩图片处理（最常见且最快的情况）
                            try:
                                img_data = pix.tobytes()

                                # 基本数据验证
                                if len(img_data) == 0:
                                    logger.debug(
                                        f"图片数据为空 (页面 {page_num + 1}, 图片 {img_index})"
                                    )
                                    raise ValueError("图片数据为空")

                                # 基本合理性检查
                                min_size = max(
                                    100, min(10000, pix.width * pix.height // 1000)
                                )
                                max_size = (
                                    pix.width * pix.height * expected_channels * 10
                                )

                                if len(img_data) < min_size:
                                    raise ValueError(
                                        f"数据太小: {len(img_data)} < {min_size}"
                                    )
                                if len(img_data) > max_size:
                                    raise ValueError(
                                        f"数据过大: {len(img_data)} > {max_size}"
                                    )

                                # 尝试作为压缩图片打开
                                pil_img = Image.open(io.BytesIO(img_data))
                                success = True
                                logger.debug(
                                    f"压缩格式处理成功 (页面 {page_num + 1}, 图片 {img_index})"
                                )

                            except Exception as compressed_error:
                                logger.debug(
                                    f"压缩格式处理失败 (页面 {page_num + 1}, 图片 {img_index}): {compressed_error}"
                                )

                            # 策略2: 尝试从原始数据格式创建
                            if not success:
                                try:
                                    img_data = pix.tobytes()

                                    # 验证数据大小
                                    if len(img_data) < expected_size:
                                        logger.debug(
                                            f"数据大小不匹配 (页面 {page_num + 1}, 图片 {img_index}): "
                                            f"期望{expected_size}字节，实际{len(img_data)}字节"
                                        )
                                        raise ValueError("数据大小不匹配")

                                    if expected_channels == 1:  # 灰度
                                        pil_img = Image.frombytes(
                                            "L", [pix.width, pix.height], img_data
                                        )
                                    elif expected_channels == 3:  # RGB
                                        pil_img = Image.frombytes(
                                            "RGB", [pix.width, pix.height], img_data
                                        )
                                    else:
                                        raise ValueError(
                                            f"不支持的通道数: {expected_channels}"
                                        )

                                    success = True
                                    logger.debug(
                                        f"原始格式处理成功 (页面 {page_num + 1}, 图片 {img_index})"
                                    )

                                except Exception as raw_error:
                                    logger.debug(
                                        f"原始格式处理失败 (页面 {page_num + 1}, 图片 {img_index}): {raw_error}"
                                    )

                            # 策略3: 尝试PNG格式
                            if not success:
                                try:
                                    img_data = pix.tobytes("png")
                                    if len(img_data) > 0:
                                        pil_img = Image.open(io.BytesIO(img_data))
                                        success = True
                                        logger.debug(
                                            f"PNG格式处理成功 (页面 {page_num + 1}, 图片 {img_index})"
                                        )
                                except Exception as png_error:
                                    logger.debug(
                                        f"PNG格式处理失败 (页面 {page_num + 1}, 图片 {img_index}): {png_error}"
                                    )

                            # 策略4: 尝试PPM格式（适用于RGB）
                            if not success and expected_channels == 3:
                                try:
                                    img_data = pix.tobytes("ppm")
                                    if len(img_data) > 0:
                                        pil_img = Image.open(io.BytesIO(img_data))
                                        success = True
                                        logger.debug(
                                            f"PPM格式处理成功 (页面 {page_num + 1}, 图片 {img_index})"
                                        )
                                except Exception as ppm_error:
                                    logger.debug(
                                        f"PPM格式处理失败 (页面 {page_num + 1}, 图片 {img_index}): {ppm_error}"
                                    )

                            # 如果所有策略都失败，记录详细信息并跳过
                            if not success:
                                logger.warning(
                                    f"图片处理失败，跳过 (页面 {page_num + 1}, 图片 {img_index}): "
                                    f"通道数={expected_channels}, 期望大小={expected_size}, "
                                    f"尺寸={pix.width}x{pix.height}, colorspace={pix.colorspace}, alpha={pix.alpha}"
                                )
                                continue
                    except Exception as e:
                        logger.warning(
                            f"PIL图片转换失败 (页面 {page_num + 1}, 图片 {img_index}): {e}"
                        )
                        continue

                    # 验证PIL图片
                    if not pil_img or pil_img.size[0] <= 0 or pil_img.size[1] <= 0:
                        logger.warning(
                            f"PIL图片无效 (页面 {page_num + 1}, 图片 {img_index})"
                        )
                        continue

                    # 检查图片尺寸是否合理（避免处理过小的图片，可能是噪点）
                    if pil_img.size[0] < 10 or pil_img.size[1] < 10:
                        logger.debug(
                            f"跳过尺寸过小的图片 (页面 {page_num + 1}, 图片 {img_index}): {pil_img.size}"
                        )
                        continue

                    # 进一步的图片质量检查
                    if not self._is_image_worth_processing(
                        pil_img, page_num + 1, img_index
                    ):
                        continue

                    # 生成唯一文件名
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    image_filename = (
                        f"{source_name}_p{page_num + 1}_img{img_index}_{timestamp}.png"
                    )
                    image_path = self.storage_path / image_filename

                    # 处理图片格式并保存
                    try:
                        # 转换为RGB格式以避免alpha通道问题
                        original_mode = pil_img.mode
                        logger.debug(
                            f"处理图片格式 (页面 {page_num + 1}, 图片 {img_index}): "
                            f"原始模式={original_mode}, 尺寸={pil_img.size}"
                        )

                        if pil_img.mode in ("RGBA", "LA", "P"):
                            # 创建白色背景
                            bg = Image.new("RGB", pil_img.size, (255, 255, 255))

                            # 处理调色板模式
                            if pil_img.mode == "P":
                                # 检查是否有透明度
                                if "transparency" in pil_img.info:
                                    pil_img = pil_img.convert("RGBA")
                                else:
                                    pil_img = pil_img.convert("RGB")

                            # 如果图片仍然有alpha通道，合成到白色背景
                            if pil_img.mode in ("RGBA", "LA"):
                                bg.paste(
                                    pil_img,
                                    mask=pil_img.split()[-1],  # 使用alpha通道作为遮罩
                                )
                                pil_img = bg
                            elif pil_img.mode == "RGB":
                                # 如果已经是RGB，直接使用
                                pass
                            else:
                                # 其他情况，直接转换为RGB
                                pil_img = pil_img.convert("RGB")

                        elif pil_img.mode not in ("RGB", "L"):
                            # 其他模式转换为RGB
                            pil_img = pil_img.convert("RGB")

                        # 保存图片，使用PNG格式以保持质量
                        pil_img.save(image_path, "PNG", optimize=True, compress_level=6)

                        final_mode = pil_img.mode
                        logger.info(
                            f"成功提取图片 (页面 {page_num + 1}, 图片 {img_index}): "
                            f"{pil_img.size[0]}x{pil_img.size[1]}, 格式: {original_mode}→{final_mode}"
                        )

                    except Exception as save_error:
                        logger.warning(
                            f"保存图片失败 (页面 {page_num + 1}, 图片 {img_index}): {save_error}"
                        )
                        # 尝试简单转换后保存
                        try:
                            simple_img = pil_img.convert("RGB")
                            simple_img.save(image_path, "PNG")
                            logger.info(
                                f"简单转换保存成功 (页面 {page_num + 1}, 图片 {img_index})"
                            )
                        except Exception as simple_error:
                            logger.warning(
                                f"简单转换也失败 (页面 {page_num + 1}, 图片 {img_index}): {simple_error}"
                            )
                            continue

                    # 获取图片在页面中的位置
                    img_rects = page.get_image_rects(xref)
                    position_x, position_y = 0.0, 0.0
                    if img_rects:
                        rect = img_rects[0]
                        position_x, position_y = float(rect.x0), float(rect.y0)

                    # 先使用本地 OCR 提取图片文字（PaddleOCR）
                    ocr_text = None
                    try:
                        if self.ocr_service and self.ocr_service.is_available():
                            ocr_text = self.ocr_service.extract_text_from_image(
                                str(image_path)
                            )
                            if ocr_text and ocr_text.strip():
                                analyzed_images_count += 1
                        else:
                            logger.debug("OCR 服务不可用，跳过图片文字提取")
                    except Exception as ocr_error:
                        logger.warning(
                            f"OCR 提取失败 (页面 {page_num + 1}, 图片 {img_index}): {ocr_error}"
                        )

                    image_data = ImageData(
                        image_path=str(image_path),
                        page_number=page_num + 1,
                        position_x=position_x,
                        position_y=position_y,
                        width=float(pix.width),
                        height=float(pix.height),
                        ocr_text=ocr_text,
                    )
                    images.append(image_data)

                    logger.info(
                        f"成功提取图片 (页面 {page_num + 1}, 图片 {img_index}): "
                        f"{pix.width}x{pix.height}, 格式: {pix.n}通道"
                    )

                    # 图表结构化尝试（使用增强的CV检测器+视觉理解）
                    try:
                        if (
                            analyzed_images_count < self.max_images_to_analyze
                            and pil_img.size[0] * pil_img.size[1] >= self.min_analysis_area
                        ):
                            # 先使用CV检测器判断是否包含图表
                            is_chart, confidence = self._is_likely_chart_image(str(image_path))
                            
                            if is_chart:
                                logger.info(
                                    f"图片 {img_index} 被识别为图表候选（置信度: {confidence:.2f}），"
                                    f"准备调用视觉API分析"
                                )
                                chart = self._maybe_analyze_chart(
                                    str(image_path), page_num + 1, position_x, position_y
                                )
                                if chart:
                                    if not hasattr(self, "_last_extracted_charts"):
                                        self._last_extracted_charts = []
                                    self._last_extracted_charts.append(chart)
                                    analyzed_images_count += 1
                                    logger.info(f"识别到图表: {chart.chart_type} 在页面 {page_num + 1}")
                            else:
                                logger.debug(
                                    f"图片 {img_index} CV检测置信度过低({confidence:.2f})，跳过视觉API分析"
                                )
                    except Exception as chart_err:
                        logger.debug(
                            f"Chart structured analysis error on page {page_num + 1}: {chart_err}"
                        )

                except Exception as e:
                    logger.warning(
                        f"提取图片失败 (页面 {page_num + 1}, 图片 {img_index}): {e}"
                    )
                    continue
                finally:
                    # 确保释放内存
                    if pix:
                        pix = None

            # 补充：对矢量绘图（如折线图、柱状图）进行区域光栅化，转成图片
            try:
                before_charts = len(getattr(self, "_last_extracted_charts", []) or [])
                drawings_images = self._extract_drawings_as_images(
                    page, page_num, source_name
                )
                for dimg in drawings_images:
                    images.append(dimg)

                after_charts = len(getattr(self, "_last_extracted_charts", []) or [])

                # 如果存在绘图但未识别出图表，进行整页或大区域兜底光栅化
                if after_charts == before_charts:
                    fallback_img = self._fallback_rasterize_page_for_chart(
                        page, page_num, source_name
                    )
                    if fallback_img:
                        images.append(fallback_img)

                # 仍未识别到图表时，基于“图x/数据来源”等标题启发式截取图表区域
                after_fallback = len(getattr(self, "_last_extracted_charts", []) or [])
                if after_fallback == before_charts:
                    heuristic_imgs = self._extract_charts_via_caption_heuristic(
                        page, page_num, source_name
                    )
                    for himg in heuristic_imgs:
                        images.append(himg)
            except Exception as draw_err:
                logger.debug(
                    f"页面 {page_num + 1} 矢量绘图光栅化失败: {draw_err}"
                )

        logger.info(f"PDF图片提取完成，成功提取 {len(images)} 个图片")
        return images

    def _is_likely_chart_image(self, image_path: str) -> tuple[bool, float]:
        """使用CV检测器判断图片是否可能是图表
        
        Returns:
            tuple[is_chart, confidence]: 是否是图表和置信度
        """
        try:
            if not self.chart_detector or not self.chart_detector.is_available():
                # 如果检测器不可用，返回低置信度，让后续处理决定
                return True, 0.3
            
            regions = self.chart_detector.detect(image_path)
            
            # 计算最高置信度的图表区域
            chart_regions = [
                r for r in regions 
                if r.type in ["line_chart", "bar_chart", "pie_chart", "scatter_chart"]
            ]
            
            if not chart_regions:
                return False, 0.0
            
            # 使用最高置信度作为判断依据
            max_confidence = max(r.confidence for r in chart_regions)
            best_region = max(chart_regions, key=lambda r: r.confidence)
            
            logger.debug(
                f"CV检测器识别到 {best_region.type}，置信度 {max_confidence:.2f}"
            )
            
            # 只有高置信度才认为是图表（减少误报和后续不必要的API调用）
            is_chart = max_confidence >= self.cv_confidence_threshold
            return is_chart, max_confidence
            
        except Exception as e:
            logger.debug(f"CV chart detection error: {e}")
            return True  # 出错时保守处理，认为可能是图表
    
    def _maybe_analyze_chart(self, image_path: str, page_number: int, position_x: float, position_y: float) -> Optional[ChartData]:
        """使用本地CV检测器粗略判断图表类型，取消远程图片理解摘要。"""
        try:
            detector = getattr(self, "chart_detector", None)
            if not detector or not detector.is_available():
                return None

            regions = detector.detect(image_path)
            if not regions:
                return None

            # 选择最高置信度的图表类型区域
            preferred_types = {"line_chart", "bar_chart", "pie_chart", "scatter_chart"}
            best = None
            for r in regions:
                if r.type in preferred_types:
                    if best is None or r.confidence > best.confidence:
                        best = r
            if not best:
                return None

            return ChartData(
                page_number=page_number,
                position_x=position_x,
                position_y=position_y,
                image_path=image_path,
                chart_type=best.type,
                title=None,
                x_axis_label=None,
                y_axis_label=None,
                series=None,
                data_points=None,
                summary=None,
            )
        except Exception as e:
            logger.debug(f"Local chart detection failed for {image_path}: {e}")
            return None

    def _extract_drawings_as_images(self, page: Any, page_num: int, source_name: str) -> List[ImageData]:
        """将页面上的矢量绘制（可能的图表）区域光栅化为图片，作为补充提取。

        增强策略：
        - 使用 page.get_drawings() 获取绘图元素的矩形范围
        - 智能过滤和合并候选区域
        - 使用更高 DPI 光栅化以提高清晰度
        - 使用CV检测器辅助判断是否为图表
        - 运行图表结构化分析，写入 charts 列表
        """
        results: List[ImageData] = []
        try:
            drawings = page.get_drawings()
            if not drawings:
                return results

            page_rect = page.rect
            page_area = (page_rect.width or 1.0) * (page_rect.height or 1.0)
            
            logger.debug(f"页面 {page_num + 1} 发现 {len(drawings)} 个绘图元素")

            # 收集候选矩形（使用更智能的过滤）
            candidates: List[fitz.Rect] = []
            for d in drawings:
                rect = d.get("rect")
                if not rect:
                    continue
                r = fitz.Rect(rect)
                area = r.get_area()
                
                # 调整阈值，更宽松地接受可能的图表区域
                if area < page_area * 0.01 or area > page_area * 0.95:
                    continue
                    
                # 过滤极端细长的元素
                if r.width == 0 or r.height == 0:
                    continue
                aspect = max(r.width, r.height) / max(1.0, min(r.width, r.height))
                if aspect > 20.0:  # 放宽从30到20
                    continue
                    
                candidates.append(r)

            if not candidates:
                logger.debug(f"页面 {page_num + 1} 没有符合条件的绘图区域")
                return results
            
            logger.debug(f"页面 {page_num + 1} 有 {len(candidates)} 个候选绘图区域")

            # 智能合并重叠/相邻矩形
            merged = self._smart_merge_rectangles(candidates, page_rect)
            
            # 限制候选数量，但增加到8个
            merged = merged[:8]
            
            logger.info(f"页面 {page_num + 1} 合并后有 {len(merged)} 个图表候选区域")

            # 对每个候选区域进行光栅化和分析
            for idx, rect in enumerate(merged):
                try:
                    # 使用更高DPI(250)提高图表清晰度
                    pix = page.get_pixmap(clip=rect, dpi=250)
                    if pix.width <= 0 or pix.height <= 0:
                        continue

                    image_filename = f"{source_name}_p{page_num + 1}_chart_draw{idx}.png"
                    image_path = self.storage_path / image_filename
                    img_bytes = pix.tobytes("png")
                    if not img_bytes:
                        continue
                    with open(image_path, "wb") as f:
                        f.write(img_bytes)

                    position_x, position_y = float(rect.x0), float(rect.y0)
                    
                    logger.debug(f"光栅化图表候选区域 {idx}: {pix.width}x{pix.height}")

                    # 先使用CV检测器判断是否真的是图表
                    is_chart, confidence = self._is_likely_chart_image(str(image_path))
                    
                    if not is_chart:
                        logger.debug(
                            f"CV检测器认为区域 {idx} 不是图表（置信度: {confidence:.2f}），跳过"
                        )
                        continue
                    
                    logger.info(
                        f"绘图区域 {idx} 被识别为图表候选（置信度: {confidence:.2f}）"
                    )

                    # 本地OCR提取图表区域中的文字（取消远程图片理解摘要）
                    ocr_text = None
                    try:
                        if self.ocr_service and self.ocr_service.is_available():
                            ocr_text = self.ocr_service.extract_text_from_image(str(image_path))
                    except Exception as e:
                        logger.debug(f"OCR failed for drawings image: {e}")

                    # 图表结构化分析
                    chart = self._maybe_analyze_chart(
                        str(image_path), page_num + 1, position_x, position_y
                    )
                    if chart:
                        if not hasattr(self, "_last_extracted_charts"):
                            self._last_extracted_charts = []
                        self._last_extracted_charts.append(chart)
                        logger.info(f"成功识别图表: {chart.chart_type} 在页面 {page_num + 1}")
                    else:
                        # CV 精细检测：在图表内部查找更精确的图表区域
                        refined_chart = self._refine_chart_detection(
                            str(image_path), page_num + 1, position_x, position_y
                        )
                        if refined_chart:
                            if not hasattr(self, "_last_extracted_charts"):
                                self._last_extracted_charts = []
                            self._last_extracted_charts.append(refined_chart)
                            logger.info(f"通过精细检测识别图表: {refined_chart.chart_type}")

                    # 记录为图片条目
                    img_data = ImageData(
                        image_path=str(image_path),
                        page_number=page_num + 1,
                        position_x=position_x,
                        position_y=position_y,
                        width=float(rect.width),
                        height=float(rect.height),
                        ocr_text=ocr_text,
                    )
                    results.append(img_data)
                except Exception as e:
                    logger.warning(
                        f"绘图区域光栅化失败 (页面 {page_num + 1}, 区域 {idx}): {e}"
                    )
        except Exception as e:
            logger.debug(f"提取矢量绘图为图片失败 (页面 {page_num + 1}): {e}")

        return results

    def _smart_merge_rectangles(self, candidates: List[Any], page_rect: Any) -> List[Any]:
        """智能合并重叠和相邻的矩形区域"""
        if not candidates:
            return []
        
        # 按位置排序
        sorted_candidates = sorted(candidates, key=lambda r: (r.y0, r.x0))
        
        merged: List[Any] = []
        for rect in sorted_candidates:
            merged_flag = False
            
            for i, existing in enumerate(merged):
                # 计算扩展区域（增加容差）
                margin = min(page_rect.width, page_rect.height) * 0.02  # 2%的边距
                
                expanded = fitz.Rect(existing)
                try:
                    expanded.inflate(margin)
                except Exception:
                    pass
                
                # 检查是否重叠或相邻
                if rect.intersects(existing) or expanded.intersects(rect):
                    # 合并矩形
                    merged[i] = existing | rect
                    merged_flag = True
                    break
            
            if not merged_flag:
                merged.append(rect)
        
        # 过滤太小的合并结果
        page_area = page_rect.width * page_rect.height
        filtered = [r for r in merged if r.get_area() >= page_area * 0.01]
        
        return filtered

    def _refine_chart_detection(self, image_path: str, page_num: int, position_x: float, position_y: float) -> Optional[ChartData]:
        """使用CV检测器精细定位图表区域并分析"""
        try:
            if not self.chart_detector or not self.chart_detector.is_available():
                return None
            
            # 使用CV检测器找到图表区域
            regions = self.chart_detector.detect(image_path)
            
            # 选择置信度最高的图表区域
            chart_regions = [r for r in regions if r.type in ("line_chart", "bar_chart", "pie_chart", "scatter_chart")]
            if not chart_regions:
                return None
            
            chart_regions.sort(key=lambda r: r.confidence, reverse=True)
            best_region = chart_regions[0]
            
            # 如果置信度太低，不处理
            if best_region.confidence < 0.55:
                return None
            
            # 裁剪出图表区域
            rx, ry, rw, rh = best_region.bbox
            from PIL import Image
            
            with Image.open(image_path) as im:
                cropped = im.crop((rx, ry, rx + rw, ry + rh))
                
                # 保存裁剪后的图表
                refined_name = f"{Path(image_path).stem}_refined.png"
                refined_path = Path(image_path).parent / refined_name
                cropped.save(refined_path, "PNG", optimize=True)
            
            # 对裁剪后的图表进行结构化分析
            adjusted_x = position_x + rx
            adjusted_y = position_y + ry
            
            chart = self._maybe_analyze_chart(str(refined_path), page_num, adjusted_x, adjusted_y)
            
            # 如果没有成功分析，至少返回检测到的类型
            if not chart:
                chart = ChartData(
                    page_number=page_num,
                    position_x=adjusted_x,
                    position_y=adjusted_y,
                    image_path=str(refined_path),
                    chart_type=best_region.type,
                    summary=f"检测到 {best_region.type}，置信度 {best_region.confidence:.2f}"
                )
            
            return chart
            
        except Exception as e:
            logger.debug(f"Refined chart detection failed: {e}")
            return None

    def _fallback_rasterize_page_for_chart(self, page: Any, page_num: int, source_name: str) -> Optional[ImageData]:
        """在矢量区域未能识别出图表时，对页面主要内容区域进行兜底光栅化并尝试图表识别。"""
        try:
            rect = page.rect
            # 裁掉上下左右少量页边距，避免页眉页脚干扰
            margin_x = rect.width * 0.05
            margin_y = rect.height * 0.05
            clip_rect = fitz.Rect(
                rect.x0 + margin_x, rect.y0 + margin_y, rect.x1 - margin_x, rect.y1 - margin_y
            )

            pix = page.get_pixmap(clip=clip_rect, dpi=180)
            if pix.width <= 0 or pix.height <= 0:
                return None

            image_filename = f"{source_name}_p{page_num + 1}_pagefallback.png"
            image_path = self.storage_path / image_filename
            img_bytes = pix.tobytes("png")
            if not img_bytes:
                return None
            with open(image_path, "wb") as f:
                f.write(img_bytes)

            # 尝试图表结构化
            chart = self._maybe_analyze_chart(
                str(image_path), page_num + 1, float(clip_rect.x0), float(clip_rect.y0)
            )
            if chart:
                if not hasattr(self, "_last_extracted_charts"):
                    self._last_extracted_charts = []
                self._last_extracted_charts.append(chart)
            else:
                # 若整页兜底仍未识别，进一步进行网格扫描切片检测，提升召回
                try:
                    grid_results = self._grid_scan_for_charts(page, page_num, source_name, clip_rect)
                    # grid 扫描中会自写入 _last_extracted_charts，并返回 ImageData 列表
                    # 这里不需要额外处理
                    pass
                except Exception as _e:
                    logger.debug(f"Grid scan for charts failed on page {page_num + 1}: {_e}")

            return ImageData(
                image_path=str(image_path),
                page_number=page_num + 1,
                position_x=float(clip_rect.x0),
                position_y=float(clip_rect.y0),
                width=float(clip_rect.width),
                height=float(clip_rect.height),
                ocr_text=None,
            )
        except Exception as e:
            logger.debug(
                f"页面 {page_num + 1} 兜底光栅化失败: {e}"
            )
            return None

    def _grid_scan_for_charts(self, page: Any, page_num: int, source_name: str, base_rect: Any) -> List[ImageData]:
        """对页面主要区域做网格化切片检测，捕捉漏检图表。
        - 将 base_rect 区域划分为 2x2 或 3x2 网格，逐块以较高 DPI 光栅化
        - 使用 CV 检测器判断是否为图表，识别到则入库并加入 _last_extracted_charts
        """
        results: List[ImageData] = []
        try:
            rect = base_rect or page.rect
            cols, rows = 3, 2
            cell_w = rect.width / cols
            cell_h = rect.height / rows

            for r in range(rows):
                for c in range(cols):
                    cell = fitz.Rect(
                        rect.x0 + c * cell_w,
                        rect.y0 + r * cell_h,
                        rect.x0 + (c + 1) * cell_w,
                        rect.y0 + (r + 1) * cell_h,
                    )

                    # 光栅化切片
                    pix = page.get_pixmap(clip=cell, dpi=220)
                    if pix.width <= 0 or pix.height <= 0:
                        continue

                    image_filename = f"{source_name}_p{page_num + 1}_grid_{r}{c}.png"
                    image_path = self.storage_path / image_filename
                    img_bytes = pix.tobytes("png")
                    if not img_bytes:
                        continue
                    with open(image_path, "wb") as f:
                        f.write(img_bytes)

                    position_x, position_y = float(cell.x0), float(cell.y0)

                    # 使用 CV 检测器判定图表
                    is_chart, confidence = self._is_likely_chart_image(str(image_path))
                    if not is_chart:
                        continue

                    # 记录图表（结构化）
                    chart = self._maybe_analyze_chart(
                        str(image_path), page_num + 1, position_x, position_y
                    )
                    if chart:
                        if not hasattr(self, "_last_extracted_charts"):
                            self._last_extracted_charts = []
                        self._last_extracted_charts.append(chart)

                    # 记录图片条目
                    results.append(
                        ImageData(
                            image_path=str(image_path),
                            page_number=page_num + 1,
                            position_x=position_x,
                            position_y=position_y,
                            width=float(cell.width),
                            height=float(cell.height),
                            ocr_text=None,
                        )
                    )

        except Exception as e:
            logger.debug(f"Grid scan error (page {page_num + 1}): {e}")

        return results

    def _associate_chart_titles(self, doc: Any, charts: List[ChartData]) -> None:
        """为每个图表匹配标题：优先匹配以“图x”/“表x”开头的标题，可在图上方或下方。"""
        try:
            # 按页聚合图表
            page_to_charts: Dict[int, List[ChartData]] = {}
            for c in charts:
                page_to_charts.setdefault(c.page_number, []).append(c)

            for page_num, page_charts in page_to_charts.items():
                page = doc[page_num - 1]
                text_blocks = self._extract_page_text_blocks(page)
                
                logger.debug(f"为页面 {page_num} 的 {len(page_charts)} 个图表匹配标题")

                # 预先筛选“强标题模式”：以 图x / 表x / Figure x / Table x / Fig. x 开头
                strong_title_patterns = [
                    r"^图\s*\d+[：:.、\s]*",
                    r"^表\s*\d+[：:.、\s]*",
                    r"^Figure\s*\d+[：:.、\s]*",
                    r"^Table\s*\d+[：:.、\s]*",
                    r"^Fig\.?\s*\d+[：:.、\s]*",
                ]
                note_prefix_patterns = [r"^注[：:]", r"^说明[：:]", r"^备注[：:]", r"^Note[：:]", r"^Source[：:]", r"数据来源"]

                for chart in page_charts:
                    best_title = None
                    best_distance = float("inf")
                    best_score = 0.0

                    # 第一阶段：优先匹配强标题（允许在图上方或下方一定范围内）
                    for block in text_blocks:
                        content = (block.get("content") or "").strip()
                        if not content or len(content) < 2:
                            continue
                        if any(re.search(p, content) for p in note_prefix_patterns):
                            continue

                        if not any(re.match(p, content, re.IGNORECASE) for p in strong_title_patterns):
                            continue

                        # 允许上方或下方匹配，取纵向绝对距离
                        dy = block["y"] - chart.position_y
                        vertical_distance = abs(dy)
                        if vertical_distance > 400:  # 强标题放宽到400像素
                            continue

                        horizontal_distance = abs(block["x"] - chart.position_x)
                        weighted_distance = vertical_distance + 0.15 * horizontal_distance

                        # 强标题基础分更高
                        title_score = 0.85
                        final_score = title_score / (1 + weighted_distance / 100.0)

                        if final_score > best_score:
                            best_score = final_score
                            best_distance = weighted_distance
                            best_title = content

                    # 第二阶段：若没有强标题匹配，回退到原有的上方最近+质量评分策略
                    if not best_title:
                        for block in text_blocks:
                            # 仍优先考虑上方，但下方在较近距离也接受
                            content = (block.get("content") or "").strip()
                            if not content or len(content) < 2:
                                continue
                            if any(re.search(p, content) for p in note_prefix_patterns):
                                continue

                            title_score = self._calculate_title_score(content, chart, block)
                            if title_score < 0.3:
                                continue

                            # 上方：block 底到 chart 顶；下方：block 顶到 chart 顶
                            above_vertical = chart.position_y - (block["y"] + block["height"])
                            below_vertical = (block["y"] - chart.position_y)

                            if above_vertical >= 0 and above_vertical <= 250:
                                vertical_distance = above_vertical
                            elif below_vertical >= 0 and below_vertical <= 150:
                                # 对下方标题收紧距离窗口
                                vertical_distance = below_vertical
                            else:
                                continue

                            horizontal_distance = abs(block["x"] - chart.position_x)
                            weighted_distance = vertical_distance + 0.2 * horizontal_distance
                            final_score = title_score / (1 + weighted_distance / 100.0)

                            if final_score > best_score:
                                best_score = final_score
                                best_distance = weighted_distance
                                best_title = content

                    if best_title:
                        chart.associated_title = best_title
                        chart.title_distance = best_distance
                        logger.info(f"图表匹配到标题: '{best_title[:50]}...' (得分: {best_score:.2f})")
                    else:
                        logger.debug(f"未找到合适的标题 for chart at ({chart.position_x}, {chart.position_y})")
                        
        except Exception as e:
            logger.warning(f"associate chart titles error: {e}", exc_info=True)

    def _calculate_title_score(self, content: str, chart: ChartData, block: Dict) -> float:
        """计算文本块作为图表标题的得分"""
        score = 0.0
        
        # 0. 强标题前缀（最高优先级）：以 图x / 表x / Figure x / Table x / Fig. x 开头
        strong_prefix_patterns = [
            r"^图\s*\d+",
            r"^表\s*\d+",
            r"^Figure\s*\d+",
            r"^Table\s*\d+",
            r"^Fig\.?\s*\d+",
        ]
        if any(re.match(p, content, re.IGNORECASE) for p in strong_prefix_patterns):
            score += 0.7

        # 1. 关键词匹配（重要）
        chart_keywords = [
            r"图\s*\d+", r"Figure\s*\d+", r"Fig\.\s*\d+",  # 图1, Figure 1, Fig. 1
            r"图表\s*\d*", r"Chart\s*\d*", r"表\s*\d+", r"Table\s*\d+", # 图表/表
            r"折线图", r"柱状图", r"饼图", r"散点图",  # 中文图表类型
            r"Line\s+Chart", r"Bar\s+Chart", r"Pie\s+Chart", r"Scatter\s+Plot",  # 英文图表类型
            r"数据来源", r"Source", r"资料来源",  # 数据来源
        ]
        
        for pattern in chart_keywords:
            if re.search(pattern, content, re.IGNORECASE):
                score += 0.4
                break

        # 1.1 排除/降权常见注释前缀
        if re.match(r"^(注|说明|备注)[:：]", content) or re.match(r"^(Source|Note)[:：]", content, re.IGNORECASE):
            score -= 0.4
        
        # 2. 长度合理性（标题通常不会太长或太短）
        length = len(content)
        if 5 <= length <= 80:
            score += 0.3
        elif 3 <= length <= 150:
            score += 0.15
        
        # 3. 位置居中性（标题往往居中）
        page_center_x = 300  # 假设页面中心约为300点
        if abs(block["x"] - page_center_x) < 100:
            score += 0.15
        
        # 4. 字体大小（如果可用，标题通常字号较大）
        # 这需要额外的字体信息，暂时跳过
        
        # 5. 如果图表已有检测到的类型，检查标题是否匹配
        if chart.chart_type:
            chart_type_keywords = {
                "line_chart": ["折线", "趋势", "line", "trend"],
                "bar_chart": ["柱状", "条形", "bar", "column"],
                "pie_chart": ["饼", "pie", "占比", "比例"],
                "scatter_chart": ["散点", "scatter", "分布"],
            }
            
            keywords = chart_type_keywords.get(chart.chart_type, [])
            if any(kw in content.lower() for kw in keywords):
                score += 0.2
        
        return min(score, 1.0)  # 最高1.0分

    def _extract_charts_via_caption_heuristic(self, page: Any, page_num: int, source_name: str) -> List[ImageData]:
        """通过标题/来源启发式定位图表区域（增强版）：
        - 使用更精确的关键词和模式匹配
        - 智能确定截取区域大小
        - 进行图表结构化识别
        """
        results: List[ImageData] = []
        try:
            text_dict = page.get_text("dict")
            blocks = text_dict.get("blocks", [])
            candidates: List[Tuple[fitz.Rect, str]] = []  # (rect, matched_text)
            
            page_rect = page.rect

            # 增强的关键词模式
            title_patterns = [
                (r"图\s*\d+[：:.]?\s*", 0.9),  # 图1: 、图 2.
                (r"Figure\s*\d+[：:.]?\s*", 0.9),  # Figure 1:
                (r"Fig\.\s*\d+[：:.]?\s*", 0.9),  # Fig. 1:
                (r"图表\s*\d*[：:.]?\s*", 0.8),  # 图表:
                (r"Chart\s*\d*[：:.]?\s*", 0.8),  # Chart:
                (r"数据来源[：:.]", 0.7),  # 数据来源:
                (r"资料来源[：:.]", 0.7),  # 资料来源:
                (r"Source[：:.]", 0.7),  # Source:
            ]
            
            for block in blocks:
                if "lines" not in block:
                    continue
                    
                content_parts = []
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        txt = span.get("text", "").strip()
                        if txt:
                            content_parts.append(txt)
                            
                content = " ".join(content_parts)
                if not content or len(content) < 2:
                    continue
                
                # 检查是否匹配任何模式
                matched = False
                confidence = 0.0
                for pattern, conf in title_patterns:
                    if re.search(pattern, content, re.IGNORECASE):
                        matched = True
                        confidence = max(confidence, conf)
                        break
                
                if not matched:
                    continue
                
                bbox = block.get("bbox")
                if not bbox:
                    continue
                    
                rect = fitz.Rect(bbox)
                
                # 根据文本内容智能确定图表区域
                # 如果是"数据来源"之类，图表在其上方
                # 如果是"图X"之类，图表也在其下方或上方
                is_source = "来源" in content or "source" in content.lower()
                
                if is_source:
                    # 数据来源通常在图表下方，图表在上方
                    top = max(page_rect.y0, rect.y0 - page_rect.height * 0.6)
                    bottom = rect.y0 - 10
                else:
                    # 标题通常在图表上方，图表在下方
                    top = rect.y1 + 5
                    bottom = min(page_rect.y1, rect.y1 + page_rect.height * 0.6)
                    
                # 水平方向留有边距
                left = max(page_rect.x0, rect.x0 - page_rect.width * 0.1)
                right = min(page_rect.x1, rect.x1 + page_rect.width * 0.1)
                
                # 确保方向正确
                if top < bottom:
                    area_rect = fitz.Rect(left, top, right, bottom)
                    
                    # 过滤太小的区域
                    if area_rect.get_area() > (page_rect.width * page_rect.height) * 0.02:
                        candidates.append((area_rect, content))
                        logger.debug(f"找到图表标题候选: '{content[:30]}...'")

            if not candidates:
                return results

            # 智能去重合并
            merged: List[Tuple[fitz.Rect, str]] = []
            for rect, text in sorted(candidates, key=lambda x: (x[0].y0, x[0].x0)):
                merged_flag = False
                for i, (m_rect, m_text) in enumerate(merged):
                    if m_rect.intersects(rect):
                        # 合并时保留置信度更高的文本
                        merged[i] = (m_rect | rect, text if len(text) < len(m_text) else m_text)
                        merged_flag = True
                        break
                if not merged_flag:
                    merged.append((rect, text))

            # 限制处理数量
            merged = merged[:4]
            
            logger.info(f"页面 {page_num + 1} 通过标题启发式找到 {len(merged)} 个图表候选区域")

            for idx, (rect, caption) in enumerate(merged):
                try:
                    # 使用更高DPI
                    pix = page.get_pixmap(clip=rect, dpi=220)
                    if pix.width <= 0 or pix.height <= 0:
                        continue
                        
                    image_filename = f"{source_name}_p{page_num + 1}_caption_{idx}.png"
                    image_path = self.storage_path / image_filename
                    img_bytes = pix.tobytes("png")
                    if not img_bytes:
                        continue
                        
                    with open(image_path, "wb") as f:
                        f.write(img_bytes)
                    
                    # CV检测确认是否为图表
                    is_chart, confidence = self._is_likely_chart_image(str(image_path))
                    if not is_chart:
                        logger.debug(
                            f"标题启发式区域 {idx} 未通过CV检测（置信度: {confidence:.2f}）"
                        )
                        continue
                    
                    logger.info(
                        f"标题启发式区域 {idx} 通过CV检测（置信度: {confidence:.2f}）"
                    )

                    # 图表结构化分析
                    chart = self._maybe_analyze_chart(
                        str(image_path), page_num + 1, float(rect.x0), float(rect.y0)
                    )
                    if chart:
                        # 如果还没有关联标题，使用检测到的标题
                        if not chart.associated_title:
                            chart.associated_title = caption

                        if not hasattr(self, "_last_extracted_charts"):
                            self._last_extracted_charts = []
                        self._last_extracted_charts.append(chart)
                        logger.info(f"通过标题启发式识别图表: '{caption[:30]}...'")

                    results.append(
                        ImageData(
                            image_path=str(image_path),
                            page_number=page_num + 1,
                            position_x=float(rect.x0),
                            position_y=float(rect.y0),
                            width=float(rect.width),
                            height=float(rect.height),
                            ocr_text=caption,  # 使用标题作为OCR文本
                        )
                    )
                except Exception as e:
                    logger.warning(f"标题启发式截取失败 (页面 {page_num + 1}, 区域 {idx}): {e}")

        except Exception as e:
            logger.warning(f"标题启发式处理失败 (页面 {page_num + 1}): {e}")

        return results

    def _is_valid_image_data(self, pix: Any) -> bool:
        """检查图片数据是否有效"""
        if not pix:
            return False

        # 检查基本属性
        if pix.width <= 0 or pix.height <= 0:
            return False

        # 检查颜色空间
        if pix.n <= 0 or pix.n > 4:
            return False

        # 检查alpha通道
        if pix.alpha < 0 or pix.alpha > 1:
            return False

        # 检查是否为支持的颜色空间
        if pix.n - pix.alpha >= 4:
            return False

        return True

    def _validate_image_bytes(
        self, img_data: bytes, width: int, height: int, channels: int
    ) -> bool:
        """验证图片字节数据是否完整"""
        if not img_data:
            return False

        expected_size = width * height * channels
        actual_size = len(img_data)

        # 允许一定的误差范围（某些格式可能有额外的元数据）
        if actual_size < expected_size * 0.9:
            return False

        return True

    def _flexible_validate_image_bytes(
        self, img_data: bytes, width: int, height: int, channels: int
    ) -> bool:
        """宽松的图片字节数据验证，专为压缩图片数据设计"""
        if not img_data:
            return False

        actual_size = len(img_data)

        # 对于压缩图片（如JPEG），数据大小可能远小于理论RGB大小
        # 只进行基本的合理性检查

        # 1. 确保有最小的合理数据量（至少100字节，对于大图片适当增加）
        min_reasonable_size = max(100, min(10000, width * height // 1000))
        if actual_size < min_reasonable_size:
            logger.debug(
                f"图片数据太小: actual={actual_size}, min_reasonable={min_reasonable_size}"
            )
            return False

        # 2. 确保数据大小不会超出合理范围（防止内存问题）
        max_reasonable_size = width * height * channels * 10  # 允许10倍于理论大小
        if actual_size > max_reasonable_size:
            logger.debug(
                f"图片数据过大: actual={actual_size}, max_reasonable={max_reasonable_size}"
            )
            return False

        # 3. 基本的数据完整性检查
        # 对于压缩数据，我们更关注数据是否存在而不是精确大小
        return True

    def extract_tables(self, doc: Any) -> List[TableData]:
        """从 PDF 文档中提取表格结构和数据，并关联相关标题"""
        tables = []

        for page_num in range(len(doc)):
            page = doc[page_num]

            # 首先提取页面上的所有文本块，用于标题检测
            page_text_blocks = self._extract_page_text_blocks(page)

            # 使用 PyMuPDF 的表格检测功能
            try:
                # 查找页面中的表格
                page_tables = page.find_tables()

                for table_index, table in enumerate(page_tables):
                    try:
                        # 提取表格数据
                        table_data = table.extract()

                        if table_data and len(table_data) > 1:  # 至少有标题行和数据行
                            # 获取表格位置
                            bbox = table.bbox
                            position_x = float(bbox[0]) if bbox else 0.0
                            position_y = float(bbox[1]) if bbox else 0.0

                            # 使用新的表格处理器处理数据
                            structured_table = (
                                self.table_processor.extract_table_structure(table_data)
                            )

                            # 查找关联的标题
                            associated_title, title_distance = self._find_associated_title(
                                page_text_blocks, position_x, position_y
                            )

                            # 生成表格的文本表示，包含标题信息
                            table_text = self._generate_enhanced_table_text(
                                structured_table, associated_title
                            )
                            if not table_text:
                                table_text = self._table_to_text(table_data)  # 备用方法

                            table_obj = TableData(
                                page_number=page_num + 1,
                                position_x=position_x,
                                position_y=position_y,
                                table_data=structured_table,
                                table_text=table_text,
                                associated_title=associated_title,
                                title_distance=title_distance,
                            )
                            tables.append(table_obj)

                    except Exception as e:
                        logger.warning(
                            f"处理表格失败 (页面 {page_num + 1}, 表格 {table_index}): {e}"
                        )
                        continue

            except Exception as e:
                logger.warning(f"页面 {page_num + 1} 表格检测失败: {e}")
                # 尝试基于文本位置的简单表格检测
                simple_tables = self._detect_simple_tables(page, page_text_blocks)
                tables.extend(simple_tables)

        # 跨页表格合并（页末 + 页首 且仅有一个标题时，视为同一张表）
        try:
            tables = self._merge_cross_page_tables(doc, tables)
        except Exception as e:
            logger.warning(f"跨页表格合并失败: {e}")

        return tables

    def _process_table_data(self, raw_table: List[List[str]]) -> Dict[str, Any]:
        """处理原始表格数据，转换为结构化格式"""
        if not raw_table:
            return {}

        # 假设第一行是标题
        headers = [
            str(cell).strip() if cell else f"Column_{i}"
            for i, cell in enumerate(raw_table[0])
        ]

        # 处理数据行
        rows = []
        for row_data in raw_table[1:]:
            row = {}
            for i, cell in enumerate(row_data):
                header = headers[i] if i < len(headers) else f"Column_{i}"
                row[header] = str(cell).strip() if cell else ""
            rows.append(row)

        return {
            "headers": headers,
            "rows": rows,
            "total_rows": len(rows),
            "total_columns": len(headers),
        }

    def _table_to_text(self, table_data: List[List[str]]) -> str:
        """将表格数据转换为文本表示"""
        if not table_data:
            return ""

        text_lines = []
        for row in table_data:
            # 清理和连接单元格内容
            cleaned_row = [str(cell).strip() if cell else "" for cell in row]
            text_lines.append(" | ".join(cleaned_row))

        return "\n".join(text_lines)

    def _extract_page_text_blocks(self, page: Any) -> List[Dict[str, Any]]:
        """从页面提取所有文本块，包含位置和内容信息（含平均字号、页面中心等）"""
        text_blocks = []
        
        try:
            text_dict = page.get_text("dict")
            page_width = float(page.rect.width)
            page_height = float(page.rect.height)
            
            for block in text_dict.get("blocks", []):
                if "lines" in block:  # 文本块
                    block_text = ""
                    block_bbox = block["bbox"]
                    sizes = []
                    
                    # 提取块中的所有文本
                    for line in block["lines"]:
                        line_text = []
                        for span in line["spans"]:
                            text = span["text"].strip()
                            size = span.get("size")
                            if text:
                                line_text.append(text)
                            if size:
                                try:
                                    sizes.append(float(size))
                                except Exception:
                                    pass
                        
                        if line_text:
                            if block_text:
                                block_text += " "
                            block_text += " ".join(line_text)
                    
                    if block_text and len(block_text.strip()) > 2:
                        avg_font = sum(sizes) / len(sizes) if sizes else None
                        text_blocks.append({
                            "content": block_text.strip(),
                            "bbox": block_bbox,
                            "x": float(block_bbox[0]),
                            "y": float(block_bbox[1]),
                            "width": float(block_bbox[2] - block_bbox[0]),
                            "height": float(block_bbox[3] - block_bbox[1]),
                            "avg_font_size": avg_font,
                            "page_center_x": page_width / 2.0,
                            "page_width": page_width,
                            "page_height": page_height,
                        })
                        
        except Exception as e:
            logger.warning(f"提取页面文本块失败: {e}")
            
        return text_blocks

    def _find_associated_title(
        self, text_blocks: List[Dict[str, Any]], table_x: float, table_y: float
    ) -> Tuple[Optional[str], Optional[float]]:
        """查找与表格关联的标题（支持上/下方，优先“表x/图x”前缀）"""

        # 窗口：上方更宽松、下方更保守
        ABOVE_MAX_DIST = 250
        BELOW_MAX_DIST = 150
        MIN_TITLE_LENGTH = 3
        MAX_TITLE_LENGTH = 200

        # 强标题前缀（锚定行首）
        strong_prefix_patterns = [
            r"^表\s*\d+[：:.、\s]*",
            r"^图\s*\d+[：:.、\s]*",
            r"^附表\s*\d+[：:.、\s]*",
            r"^Table\s*\d+[：:.、\s]*",
            r"^Figure\s*\d+[：:.、\s]*",
            r"^Fig\.?\s*\d+[：:.、\s]*",
        ]
        # 一般标题关键词
        soft_keywords = [
            r"表\s*\d+", r"图\s*\d+", r"附表\s*\d+",
            r"Table\s*\d+", r"Figure\s*\d+", r"Fig\.?\s*\d+",
            r"统计", r"数据", r"分析", r"情况", r"结构", r"明细", r"汇总",
        ]
        # 排除注释/来源类前缀
        note_prefix_patterns = [r"^注[：:]", r"^说明[：:]", r"^备注[：:]", r"^Note[：:]", r"^Source[：:]", r"^资料来源", r"数据来源"]

        best_title = None
        best_distance = float("inf")
        best_score = 0.0

        for block in text_blocks:
            content = (block.get("content") or "").strip()
            if not content or len(content) < MIN_TITLE_LENGTH or len(content) > MAX_TITLE_LENGTH:
                continue
            if any(re.search(p, content) for p in note_prefix_patterns):
                continue

            # 计算与表格的上下方距离
            above_vertical = table_y - (block["y"] + block["height"])  # block 底到表顶
            below_vertical = block["y"] - table_y                        # block 顶到表顶

            if above_vertical >= 0 and above_vertical <= ABOVE_MAX_DIST:
                vertical_distance = above_vertical
            elif below_vertical >= 0 and below_vertical <= BELOW_MAX_DIST:
                vertical_distance = below_vertical
            else:
                continue

            horizontal_distance = abs(block["x"] - table_x)
            weighted_distance = vertical_distance + 0.2 * horizontal_distance

            # 打分：强前缀 > 软关键词 > 结构特征
            score = 0.0
            if any(re.match(p, content, re.IGNORECASE) for p in strong_prefix_patterns):
                score += 0.85
            elif any(re.search(p, content, re.IGNORECASE) for p in soft_keywords):
                score += 0.35

            # 长度合理性
            length = len(content)
            if 6 <= length <= 60:
                score += 0.2
            elif 4 <= length <= 100:
                score += 0.08

            # 标题风格约束：居中、行内不以句号/破折号/逗号/分号结尾
            if abs(block.get("x", 0) + block.get("width", 0)/2 - block.get("page_center_x", 0)) < max(120.0, 0.18 * block.get("page_width", 1000.0)):
                score += 0.12
            if re.search(r"[。．\.；;，,―—-]\s*$", content):
                score -= 0.25

            # 字号约束：标题通常字号更大
            avg_font = block.get("avg_font_size")
            if avg_font and avg_font >= 9:  # 经验阈值
                score += 0.08
            elif avg_font and avg_font <= 7:
                score -= 0.08

            final_score = score / (1 + weighted_distance / 100.0)

            if final_score > best_score:
                best_score = final_score
                best_title = content
                best_distance = weighted_distance

        if best_title:
            logger.debug(f"找到关联标题: '{best_title}', 距离: {best_distance:.1f}, 得分: {best_score:.2f}")
            return best_title, best_distance
        else:
            logger.debug("未找到关联标题")
            return None, None

    def _is_strong_table_title(self, text: Optional[str]) -> bool:
        """是否为以 表x/图x/Figure x/Table x/Fig. x 开头的强标题。"""
        if not text:
            return False
        text = text.strip()
        patterns = [
            r"^表\s*\d+[：:.、\s]*",
            r"^图\s*\d+[：:.、\s]*",
            r"^附表\s*\d+[：:.、\s]*",
            r"^Table\s*\d+[：:.、\s]*",
            r"^Figure\s*\d+[：:.、\s]*",
            r"^Fig\.?\s*\d+[：:.、\s]*",
        ]
        return any(re.match(p, text, re.IGNORECASE) for p in patterns)

    def _headers_similar(self, h1: Optional[List[str]], h2: Optional[List[str]]) -> bool:
        """粗略判断两组表头是否相似。"""
        if not h1 or not h2:
            return True  # 没有表头信息时放宽
        n1 = [str(x).strip().lower() for x in h1]
        n2 = [str(x).strip().lower() for x in h2]
        if n1 == n2:
            return True
        set1, set2 = set(n1), set(n2)
        inter = len(set1 & set2)
        denom = max(1, min(len(set1), len(set2)))
        return inter / denom >= 0.5

    def _merge_cross_page_tables(self, doc: Any, tables: List[TableData]) -> List[TableData]:
        """将跨页的表格进行合并：
        - 条件：前页末尾表格与后一页开头表格；且两者之间总共只有一个强标题（表x/图x）
        - 操作：合并数据行、保留一个标题、重新生成文本
        """
        if not tables:
            return tables

        # 按页分组并按页面内 Y 坐标排序
        page_to_tables: Dict[int, List[TableData]] = {}
        for t in tables:
            page_to_tables.setdefault(t.page_number, []).append(t)
        for p in page_to_tables:
            page_to_tables[p].sort(key=lambda t: t.position_y)

        to_remove: set = set()

        max_page = len(doc)
        for p in range(1, max_page):  # p 与 p+1 成对检查
            curr_list = page_to_tables.get(p, [])
            next_list = page_to_tables.get(p + 1, [])
            if not curr_list or not next_list:
                continue

            prev_table = curr_list[-1]  # 当前页最后一个
            next_table = next_list[0]   # 下一页第一个

            # 位置约束：页末/页首
            try:
                prev_height = float(doc[p - 1].rect.height)
                next_height = float(doc[p].rect.height)
            except Exception:
                # 无法获取页面尺寸时，退化为仅使用绝对阈值
                prev_height = 800.0
                next_height = 800.0

            is_prev_near_bottom = prev_table.position_y >= 0.6 * prev_height
            is_next_near_top = next_table.position_y <= 0.25 * next_height
            if not (is_prev_near_bottom and is_next_near_top):
                continue

            # 标题约束：两者之间“只有一个强标题”
            strong_prev = self._is_strong_table_title(getattr(prev_table, "associated_title", None))
            strong_next = self._is_strong_table_title(getattr(next_table, "associated_title", None))

            # 允许：恰好一个强标题；或二者强标题文本一致（编号相同）
            def _normalize_title_num(text: Optional[str]) -> Optional[str]:
                if not text:
                    return None
                m = re.match(r"^(表|图|Table|Figure|Fig\.?)[\s\u00A0]*([0-9]+)", text, re.IGNORECASE)
                return m.group(2) if m else None

            only_one_strong = (strong_prev and not strong_next) or (not strong_prev and strong_next)
            both_same_num = False
            if strong_prev and strong_next:
                n1 = _normalize_title_num(prev_table.associated_title)
                n2 = _normalize_title_num(next_table.associated_title)
                both_same_num = (n1 is not None and n1 == n2)

            if not (only_one_strong or both_same_num):
                continue

            # 表头一致性（放宽）
            prev_headers = (prev_table.table_data or {}).get("headers")
            next_headers = (next_table.table_data or {}).get("headers")
            if not self._headers_similar(prev_headers, next_headers):
                continue

            # 执行合并：将 next_table 的行并入 prev_table
            prev_rows = (prev_table.table_data or {}).get("rows") or []
            next_rows = (next_table.table_data or {}).get("rows") or []
            merged_rows = list(prev_rows) + list(next_rows)

            # 更新结构化表格数据
            if prev_table.table_data is None:
                prev_table.table_data = {}
            prev_table.table_data["rows"] = merged_rows
            if prev_headers:
                prev_table.table_data["total_columns"] = len(prev_headers)
            prev_table.table_data["total_rows"] = len(merged_rows)

            # 标记跨页元数据
            metadata = (prev_table.table_data.get("metadata") or {}).copy()
            metadata["spans_pages"] = True
            merged_pages = set(metadata.get("merged_pages", []) or [])
            merged_pages.update([p, p + 1])
            metadata["merged_pages"] = sorted(list(merged_pages))
            prev_table.table_data["metadata"] = metadata

            # 标题：保留强标题（若只有一侧有强标题则沿用它）
            if only_one_strong:
                prev_table.associated_title = (
                    prev_table.associated_title if strong_prev else next_table.associated_title
                )
            else:
                # 两侧强标题一致，任选其一
                prev_table.associated_title = prev_table.associated_title or next_table.associated_title

            # 距离：取较小或保留已有
            try:
                distances = [d for d in [prev_table.title_distance, next_table.title_distance] if d is not None]
                if distances:
                    prev_table.title_distance = min(distances)
            except Exception:
                pass

            # 重新生成表格文本
            try:
                prev_table.table_text = self._generate_enhanced_table_text(
                    prev_table.table_data, getattr(prev_table, "associated_title", None)
                ) or prev_table.table_text
            except Exception:
                pass

            # 删除 next_table，保留 prev_table
            to_remove.add(id(next_table))

        # 返回过滤后的表格列表
        merged_list: List[TableData] = [t for t in tables if id(t) not in to_remove]
        return merged_list

    def _generate_enhanced_table_text(
        self, structured_table: Dict[str, Any], associated_title: Optional[str]
    ) -> str:
        """生成包含标题信息的增强表格文本"""
        
        # 使用表格处理器生成基础CSV文本
        base_text = self.table_processor.convert_to_csv(structured_table)
        
        if not base_text:
            return ""
            
        # 如果有关联标题，将其添加到表格文本前面
        if associated_title:
            enhanced_text = f"标题: {associated_title}\n\n{base_text}"
            
            # 如果标题包含表格编号，也可以生成更详细的描述
            if re.search(r"表\s*\d+", associated_title):
                table_description = f"这是{associated_title}的详细数据:\n{base_text}"
                return table_description
            else:
                return enhanced_text
        else:
            return base_text

    def _detect_simple_tables(self, page: Any, page_text_blocks: List[Dict[str, Any]] = None) -> List[TableData]:
        """基于文本位置的简单表格检测（备用方法）"""
        tables = []

        try:
            # 如果没有提供文本块，先提取
            if page_text_blocks is None:
                page_text_blocks = self._extract_page_text_blocks(page)
                
            # 获取页面文本和位置信息
            text_dict = page.get_text("dict")

            # 查找可能的表格模式（多行相似的文本布局）
            potential_tables = self._find_table_patterns(text_dict)

            for table_info in potential_tables:
                table_data = self._extract_table_from_pattern(table_info, page_text_blocks)
                if table_data:
                    tables.append(table_data)

        except Exception as e:
            logger.warning(f"简单表格检测失败: {e}")

        return tables

    def _find_table_patterns(self, text_dict: Dict) -> List[Dict]:
        """查找可能的表格模式"""
        # 这里实现简单的表格模式识别
        # 基于文本块的位置和对齐方式
        patterns = []

        # 收集所有文本块的位置信息
        text_blocks = []
        for block in text_dict.get("blocks", []):
            if "lines" in block:
                for line in block["lines"]:
                    for span in line["spans"]:
                        if span["text"].strip():
                            text_blocks.append(
                                {
                                    "text": span["text"].strip(),
                                    "bbox": span["bbox"],
                                    "x": span["bbox"][0],
                                    "y": span["bbox"][1],
                                }
                            )

        # 按 Y 坐标分组（行）
        rows = {}
        for block in text_blocks:
            y = round(block["y"], 1)  # 四舍五入以处理轻微的位置差异
            if y not in rows:
                rows[y] = []
            rows[y].append(block)

        # 查找具有相似列结构的连续行
        sorted_y = sorted(rows.keys())
        for i in range(len(sorted_y) - 2):  # 至少需要3行才能构成表格
            current_rows = [
                rows[sorted_y[j]] for j in range(i, min(i + 5, len(sorted_y)))
            ]
            if self._is_table_pattern(current_rows):
                patterns.append(
                    {
                        "rows": current_rows,
                        "start_y": sorted_y[i],
                        "end_y": sorted_y[min(i + 4, len(sorted_y) - 1)],
                    }
                )

        return patterns

    def _is_table_pattern(self, rows: List[List[Dict]]) -> bool:
        """判断是否为表格模式"""
        if len(rows) < 3:
            return False

        # 检查每行是否有相似数量的列
        col_counts = [len(row) for row in rows]
        avg_cols = sum(col_counts) / len(col_counts)

        # 列数差异不应该太大
        if max(col_counts) - min(col_counts) > 2:
            return False

        # 检查列位置是否对齐
        for i in range(1, len(rows)):
            if not self._rows_aligned(rows[0], rows[i]):
                return False

        return True

    def _rows_aligned(self, row1: List[Dict], row2: List[Dict]) -> bool:
        """检查两行是否对齐"""
        if abs(len(row1) - len(row2)) > 1:
            return False

        # 检查 X 坐标是否相似
        x1_positions = sorted([block["x"] for block in row1])
        x2_positions = sorted([block["x"] for block in row2])

        min_len = min(len(x1_positions), len(x2_positions))
        for i in range(min_len):
            if abs(x1_positions[i] - x2_positions[i]) > 20:  # 允许20像素的误差
                return False

        return True

    def _extract_table_from_pattern(self, pattern: Dict, page_text_blocks: List[Dict[str, Any]] = None) -> Optional[TableData]:
        """从识别的模式中提取表格数据"""
        try:
            rows_data = []
            for row in pattern["rows"]:
                # 按 X 坐标排序
                sorted_blocks = sorted(row, key=lambda x: x["x"])
                row_texts = [block["text"] for block in sorted_blocks]
                rows_data.append(row_texts)

            if len(rows_data) < 2:
                return None

            # 处理表格数据
            processed_table = self._process_table_data(rows_data)

            # 计算表格位置（使用第一行第一列的位置）
            first_row = pattern["rows"][0]
            if first_row:
                position_x = min(block["x"] for block in first_row)
                position_y = pattern["start_y"]
            else:
                position_x, position_y = 0.0, 0.0

            # 查找关联标题（如果提供了文本块）
            associated_title = None
            title_distance = None
            if page_text_blocks:
                associated_title, title_distance = self._find_associated_title(
                    page_text_blocks, position_x, position_y
                )

            # 生成增强的表格文本
            table_text = self._generate_enhanced_table_text(processed_table, associated_title)
            if not table_text:
                table_text = self._table_to_text(rows_data)

            return TableData(
                page_number=1,  # 需要从上下文获取页码
                position_x=float(position_x),
                position_y=float(position_y),
                table_data=processed_table,
                table_text=table_text,
                associated_title=associated_title,
                title_distance=title_distance,
            )

        except Exception as e:
            logger.warning(f"从模式提取表格失败: {e}")
            return None

    def extract_formulas(self, doc: Any) -> List[FormulaData]:
        """从 PDF 文档中识别和提取数学公式"""
        formulas = []

        for page_num in range(len(doc)):
            page = doc[page_num]

            try:
                # 方法1: 基于字体和符号的公式检测
                font_based_formulas = self._detect_formulas_by_font(page, page_num)
                formulas.extend(font_based_formulas)

                # 方法2: 基于数学符号的公式检测
                symbol_based_formulas = self._detect_formulas_by_symbols(page, page_num)
                formulas.extend(symbol_based_formulas)

                # 方法3: 基于图像的公式检测（如果公式是以图像形式嵌入的）
                image_based_formulas = self._detect_formulas_in_images(page, page_num)
                formulas.extend(image_based_formulas)

            except Exception as e:
                logger.warning(f"页面 {page_num + 1} 公式提取失败: {e}")

        # 去重和清理
        formulas = self._deduplicate_formulas(formulas)
        return formulas

    def _detect_formulas_by_font(self, page: Any, page_num: int) -> List[FormulaData]:
        """基于字体特征检测数学公式"""
        formulas = []

        try:
            text_dict = page.get_text("dict")

            for block in text_dict.get("blocks", []):
                if "lines" not in block:
                    continue

                for line in block["lines"]:
                    formula_spans = []
                    formula_text = ""

                    for span in line["spans"]:
                        text = span["text"]
                        font = span.get("font", "").lower()

                        # 检测数学字体或包含数学符号的文本
                        if (
                            self._is_math_font(font)
                            or self._contains_math_symbols(text)
                            or self._is_formula_pattern(text)
                        ):

                            formula_spans.append(span)
                            formula_text += text

                    if formula_spans and len(formula_text.strip()) > 2:
                        # 计算公式位置
                        bbox = self._get_spans_bbox(formula_spans)

                        # 使用新的公式处理器转换为 LaTeX 格式
                        latex_content = self.formula_processor.convert_to_latex(
                            formula_text
                        )
                        text_description = (
                            self.formula_processor.generate_formula_description(
                                latex_content
                            )
                        )

                        formula = FormulaData(
                            page_number=page_num + 1,
                            position_x=float(bbox[0]),
                            position_y=float(bbox[1]),
                            latex_content=latex_content,
                            text_description=text_description,
                        )
                        formulas.append(formula)

        except Exception as e:
            logger.warning(f"基于字体的公式检测失败: {e}")

        return formulas

    def _detect_formulas_by_symbols(
        self, page: Any, page_num: int
    ) -> List[FormulaData]:
        """基于数学符号检测公式"""
        formulas = []

        try:
            # 获取页面文本
            text = page.get_text()

            # 使用正则表达式查找数学表达式
            math_patterns = [
                r"[a-zA-Z]\s*[=]\s*[^a-zA-Z\s]{3,}",  # 变量赋值公式
                r"[∫∑∏][^∫∑∏]{2,}",  # 积分、求和、乘积
                r"[a-zA-Z]\^[0-9\{\}]+",  # 指数
                r"[a-zA-Z]_[0-9\{\}]+",  # 下标
                r"\\frac\{[^}]+\}\{[^}]+\}",  # 分数
                r"\\sqrt\{[^}]+\}",  # 平方根
                r"[α-ωΑ-Ω][^a-zA-Z\s]{0,10}",  # 希腊字母开头的表达式
                r"[a-zA-Z]+\([a-zA-Z0-9,\s]+\)\s*[=≈≠<>≤≥]",  # 函数等式
            ]

            for pattern in math_patterns:
                matches = re.finditer(pattern, text)
                for match in matches:
                    formula_text = match.group().strip()
                    if len(formula_text) > 2:
                        # 尝试找到公式在页面中的位置
                        position = self._find_text_position(page, formula_text)

                        latex_content = self.formula_processor.convert_to_latex(
                            formula_text
                        )
                        text_description = (
                            self.formula_processor.generate_formula_description(
                                latex_content
                            )
                        )

                        formula = FormulaData(
                            page_number=page_num + 1,
                            position_x=position[0] if position else 0.0,
                            position_y=position[1] if position else 0.0,
                            latex_content=latex_content,
                            text_description=text_description,
                        )
                        formulas.append(formula)

        except Exception as e:
            logger.warning(f"基于符号的公式检测失败: {e}")

        return formulas

    def _detect_formulas_in_images(self, page: Any, page_num: int) -> List[FormulaData]:
        """检测图像中的数学公式"""
        formulas = []

        # 这里可以集成 OCR 或专门的公式识别服务
        # 暂时返回空列表，可以在后续版本中实现

        return formulas

    def _is_math_font(self, font_name: str) -> bool:
        """判断是否为数学字体"""
        math_fonts = [
            "symbol",
            "math",
            "times",
            "cambria",
            "stix",
            "computer modern",
            "latin modern",
            "tex",
        ]
        return any(math_font in font_name for math_font in math_fonts)

    def _contains_math_symbols(self, text: str) -> bool:
        """检查文本是否包含数学符号"""
        math_symbols = {
            "∫",
            "∑",
            "∏",
            "√",
            "∞",
            "∂",
            "∇",
            "∆",
            "∈",
            "∉",
            "⊂",
            "⊃",
            "∪",
            "∩",
            "≈",
            "≠",
            "≤",
            "≥",
            "±",
            "∓",
            "×",
            "÷",
            "∝",
            "∴",
            "α",
            "β",
            "γ",
            "δ",
            "ε",
            "ζ",
            "η",
            "θ",
            "ι",
            "κ",
            "λ",
            "μ",
            "ν",
            "ξ",
            "ο",
            "π",
            "ρ",
            "σ",
            "τ",
            "υ",
            "φ",
            "χ",
            "ψ",
            "ω",
            "Α",
            "Β",
            "Γ",
            "Δ",
            "Ε",
            "Ζ",
            "Η",
            "Θ",
            "Ι",
            "Κ",
            "Λ",
            "Μ",
            "Ν",
            "Ξ",
            "Ο",
            "Π",
            "Ρ",
            "Σ",
            "Τ",
            "Υ",
            "Φ",
            "Χ",
            "Ψ",
            "Ω",
        }
        return any(symbol in text for symbol in math_symbols)

    def _is_formula_pattern(self, text: str) -> bool:
        """检查文本是否符合公式模式"""
        # 检查是否包含等号和数学运算符
        if "=" in text and any(op in text for op in ["+", "-", "*", "/", "^", "_"]):
            return True

        # 检查是否包含函数调用模式
        if re.search(r"[a-zA-Z]+\([^)]*\)", text):
            return True

        # 检查是否包含上下标
        if re.search(r"[a-zA-Z][_^][0-9a-zA-Z]", text):
            return True

        return False

    def _get_spans_bbox(self, spans: List[Dict]) -> Tuple[float, float, float, float]:
        """计算多个 span 的边界框"""
        if not spans:
            return (0.0, 0.0, 0.0, 0.0)

        x0 = min(span["bbox"][0] for span in spans)
        y0 = min(span["bbox"][1] for span in spans)
        x1 = max(span["bbox"][2] for span in spans)
        y1 = max(span["bbox"][3] for span in spans)

        return (x0, y0, x1, y1)

    def _find_text_position(
        self, page: Any, text: str
    ) -> Optional[Tuple[float, float]]:
        """在页面中查找文本的位置"""
        try:
            text_instances = page.search_for(text)
            if text_instances:
                rect = text_instances[0]
                return (float(rect.x0), float(rect.y0))
        except:
            pass
        return None

    def _text_to_latex(self, text: str) -> str:
        """将文本转换为 LaTeX 格式（简单实现）"""
        # 这里实现基本的文本到 LaTeX 转换
        latex = text

        # 替换常见符号
        replacements = {
            "∫": "\\int",
            "∑": "\\sum",
            "∏": "\\prod",
            "√": "\\sqrt",
            "∞": "\\infty",
            "∂": "\\partial",
            "∇": "\\nabla",
            "∆": "\\Delta",
            "≈": "\\approx",
            "≠": "\\neq",
            "≤": "\\leq",
            "≥": "\\geq",
            "±": "\\pm",
            "∓": "\\mp",
            "×": "\\times",
            "÷": "\\div",
            "α": "\\alpha",
            "β": "\\beta",
            "γ": "\\gamma",
            "δ": "\\delta",
            "π": "\\pi",
            "θ": "\\theta",
            "λ": "\\lambda",
            "μ": "\\mu",
            "σ": "\\sigma",
            "φ": "\\phi",
            "ω": "\\omega",
        }

        for symbol, latex_symbol in replacements.items():
            latex = latex.replace(symbol, latex_symbol)

        # 处理上下标
        latex = re.sub(r"([a-zA-Z])\^([0-9a-zA-Z])", r"\1^{\2}", latex)
        latex = re.sub(r"([a-zA-Z])_([0-9a-zA-Z])", r"\1_{\2}", latex)

        return latex

    def _formula_to_description(self, formula: str) -> str:
        """为公式生成自然语言描述"""
        # 这里实现基本的公式描述生成
        description = f"数学公式: {formula}"

        # 添加一些基本的描述
        if "=" in formula:
            description += " (等式)"
        if "∫" in formula or "\\int" in formula:
            description += " (包含积分)"
        if "∑" in formula or "\\sum" in formula:
            description += " (包含求和)"
        if "^" in formula:
            description += " (包含指数)"
        if "_" in formula:
            description += " (包含下标)"

        return description

    def _deduplicate_formulas(self, formulas: List[FormulaData]) -> List[FormulaData]:
        """去除重复的公式"""
        seen = set()
        unique_formulas = []

        for formula in formulas:
            # 使用 LaTeX 内容作为去重标准
            key = formula.latex_content.strip()
            if key and key not in seen:
                seen.add(key)
                unique_formulas.append(formula)

        return unique_formulas

    def _is_image_worth_processing(
        self, pil_img: Image.Image, page_num: int, img_index: int
    ) -> bool:
        """检查图片是否值得进一步处理（过滤噪点、损坏图片等）"""
        try:
            width, height = pil_img.size

            # 1. 尺寸检查 - 过小的图片通常是噪点
            if width < 20 or height < 20:
                logger.debug(
                    f"跳过过小图片 (页面 {page_num}, 图片 {img_index}): {width}x{height}"
                )
                return False

            # 2. 纵横比检查 - 过于极端的纵横比可能是分隔线等
            aspect_ratio = max(width, height) / min(width, height)
            if aspect_ratio > 20:  # 纵横比超过20:1
                logger.debug(
                    f"跳过极端纵横比图片 (页面 {page_num}, 图片 {img_index}): "
                    f"{width}x{height}, 比例={aspect_ratio:.1f}"
                )
                return False

            # 3. 面积检查 - 面积太小的图片可能是装饰性元素
            area = width * height
            if area < 400:  # 小于20x20的面积
                logger.debug(
                    f"跳过小面积图片 (页面 {page_num}, 图片 {img_index}): "
                    f"面积={area}像素"
                )
                return False

            # 4. 简单的颜色多样性检查（防止纯色块）
            try:
                # 转换为RGB以便分析
                rgb_img = pil_img.convert("RGB") if pil_img.mode != "RGB" else pil_img

                # 获取缩略图以加速分析
                thumbnail = rgb_img.copy()
                thumbnail.thumbnail((50, 50), Image.Resampling.LANCZOS)

                # 获取颜色数量
                colors = thumbnail.getcolors(maxcolors=256)
                if colors and len(colors) < 3:  # 颜色数量少于3种
                    logger.debug(
                        f"跳过单调图片 (页面 {page_num}, 图片 {img_index}): "
                        f"仅{len(colors)}种颜色"
                    )
                    return False

            except Exception as color_error:
                # 颜色分析失败不影响主流程
                logger.debug(
                    f"颜色分析失败 (页面 {page_num}, 图片 {img_index}): {color_error}"
                )

            return True

        except Exception as e:
            logger.warning(f"图片质量检查失败 (页面 {page_num}, 图片 {img_index}): {e}")
            # 检查失败时默认保留图片
            return True
