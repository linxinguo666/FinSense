"""
Vision Understanding service module using Qwen VL model.
Provides image understanding and analysis capabilities.
"""

import base64
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from openai import OpenAI

logger = logging.getLogger(__name__)


class VisionService:
    """
    Vision service for understanding and analyzing images using Qwen VL model.
    Provides image description, text extraction, and content analysis.
    """

    def __init__(self, api_key: str = None, base_url: str = None):
        """
        Initialize vision service.

        Args:
            api_key: API key for Qwen service
            base_url: Base URL for Qwen API
        """
        self.api_key = api_key or "your-api-key-here"
        self.base_url = base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1"

        try:
            self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            self.available = True
            logger.info("Vision service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize vision service: {e}")
            self.available = False

    def is_available(self) -> bool:
        """Check if vision service is available."""
        return self.available

    def encode_image_to_base64(self, image_path: str) -> str:
        """
        Encode image to base64 string.

        Args:
            image_path: Path to the image file

        Returns:
            Base64 encoded image string
        """
        try:
            with open(image_path, "rb") as image_file:
                encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
                return encoded_string
        except Exception as e:
            logger.error(f"Failed to encode image {image_path}: {e}")
            raise

    def understand_image(
        self,
        image_path: str,
        query: str = "请详细描述这张图片的内容，包括文字、图表、图形等所有可见元素。",
    ) -> Optional[str]:
        """
        Understand image content using Qwen VL model.

        Args:
            image_path: Path to the image file
            query: Question about the image

        Returns:
            Image understanding result or None if failed
        """
        if not self.available:
            logger.warning("Vision service is not available")
            return None

        try:
            # Encode image to base64
            base64_image = self.encode_image_to_base64(image_path)

            # Prepare the message with image
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": query},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            },
                        },
                    ],
                }
            ]

            # Call Qwen VL API
            response = self.client.chat.completions.create(
                model="qwen-vl-plus",
                messages=messages,
                temperature=0.1,
                max_tokens=1000,
            )

            result = response.choices[0].message.content
            logger.debug(
                f"Vision analysis completed for {image_path}: {len(result)} characters"
            )
            return result

        except Exception as e:
            logger.error(f"Vision understanding failed for {image_path}: {e}")
            return None

    def extract_text_from_image(self, image_path: str) -> Optional[str]:
        """
        Extract text content from image using vision model.

        Args:
            image_path: Path to the image file

        Returns:
            Extracted text or None if extraction fails
        """
        query = """请从这张图片中提取所有可见的文字内容。
要求：
1. 只返回图片中的文字，不要添加任何描述
2. 保持原有的格式和布局
3. 如果是表格，请保持表格结构
4. 如果没有文字，请返回"无文字内容"
"""

        result = self.understand_image(image_path, query)

        if result and result.strip() and result != "无文字内容":
            logger.debug(f"Extracted text from {image_path}: {len(result)} characters")
            return result
        else:
            logger.debug(f"No text found in image: {image_path}")
            return None

    def analyze_financial_document_image(self, image_path: str) -> Optional[str]:
        """
        Analyze financial document image for specific content.

        Args:
            image_path: Path to the image file

        Returns:
            Financial analysis result or None if failed
        """
        query = """这是一张来自金融文档的图片，请分析并描述：
1. 图片类型（表格、图表、文本、公式等）
2. 主要内容和数据
3. 关键数字和指标
4. 如果是图表，请描述图表类型和显示的趋势
5. 如果是表格，请描述表格结构和主要数据
6. 任何重要的金融术语或概念

请提供详细而准确的分析。"""

        return self.understand_image(image_path, query)

    def extract_chart_structured_data(self, image_path: str) -> Optional[dict]:
        """
        Analyze an image and return structured chart data in JSON.

        Returns a dict with keys: chart_type, title, x_axis_label, y_axis_label,
        series (dict), data_points (list of {x, y, series?}), summary.
        """
        query = (
            "请识别这张图片是否为图表。如果是图表，请仅输出JSON（不要包含任何多余文字），"
            "字段包括: chart_type(如 line/bar/pie/scatter/area), title, x_axis_label, "
            "y_axis_label, series(对象，键为系列名，值为该系列的说明或单位), "
            "data_points(数组，每个元素包含 x, y, series 可选), summary(50-120字中文总结)。"
            "如果不是图表，请返回 {\"chart_type\": null}."
        )

        result_text = self.understand_image(image_path, query)
        if not result_text:
            return None

        # Try to locate JSON within text
        try:
            # Direct parse
            return json.loads(result_text)
        except Exception:
            # Fallback: extract the first JSON object
            try:
                start = result_text.find("{")
                end = result_text.rfind("}")
                if start != -1 and end != -1 and end > start:
                    snippet = result_text[start : end + 1]
                    return json.loads(snippet)
            except Exception:
                pass

        logger.debug("Structured chart JSON parse failed; returning None")
        return None

    def batch_understand_images(
        self, image_paths: List[str], query: str = None
    ) -> List[Dict[str, any]]:
        """
        Understand multiple images in batch.

        Args:
            image_paths: List of image file paths
            query: Question about the images

        Returns:
            List of understanding results
        """
        results = []

        for image_path in image_paths:
            try:
                if query:
                    understanding = self.understand_image(image_path, query)
                else:
                    understanding = self.analyze_financial_document_image(image_path)

                result = {
                    "image_path": image_path,
                    "understanding": understanding,
                    "success": understanding is not None,
                }
                results.append(result)

            except Exception as e:
                logger.error(f"Failed to understand image {image_path}: {e}")
                results.append(
                    {
                        "image_path": image_path,
                        "understanding": None,
                        "success": False,
                        "error": str(e),
                    }
                )

        logger.info(
            f"Batch processed {len(image_paths)} images with vision understanding"
        )
        return results

    def get_service_info(self) -> Dict[str, any]:
        """
        Get vision service information.

        Returns:
            Dictionary with service information
        """
        return {
            "available": self.available,
            "model": "qwen-vl-plus",
            "capabilities": [
                "image_understanding",
                "text_extraction",
                "financial_analysis",
                "chart_analysis",
                "table_analysis",
            ],
            "api_base_url": self.base_url,
        }


# Global vision service instance
vision_service = VisionService()


def get_vision_service() -> VisionService:
    """
    Get the global vision service instance.

    Returns:
        VisionService instance
    """
    return vision_service
