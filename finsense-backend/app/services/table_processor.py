"""
表格处理服务模块
提供表格结构化数据提取、格式转换等功能
"""

import csv
import io
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd

logger = logging.getLogger(__name__)


class TableProcessor:
    """表格处理器，提供表格数据提取和格式转换功能"""

    def __init__(self):
        """初始化表格处理器"""
        self.supported_formats = ["json", "csv", "dict", "dataframe"]

    def extract_table_structure(
        self, raw_table_data: List[List[str]]
    ) -> Dict[str, Any]:
        """
        从原始表格数据中提取结构化信息

        Args:
            raw_table_data: 原始表格数据，二维列表格式

        Returns:
            结构化的表格数据字典
        """
        if not raw_table_data or not raw_table_data[0]:
            return {}

        try:
            # 清理数据
            cleaned_data = self._clean_table_data(raw_table_data)

            # 检测表格结构
            structure_info = self._analyze_table_structure(cleaned_data)

            # 提取标题行
            headers = self._extract_headers(cleaned_data, structure_info)

            # 提取数据行
            data_rows = self._extract_data_rows(cleaned_data, structure_info, headers)

            # 检测数据类型
            column_types = self._detect_column_types(data_rows, headers)

            # 构建结构化数据
            structured_data = {
                "headers": headers,
                "rows": data_rows,
                "structure_info": structure_info,
                "column_types": column_types,
                "total_rows": len(data_rows),
                "total_columns": len(headers),
                "metadata": {
                    "has_header": structure_info.get("has_header", True),
                    "has_merged_cells": structure_info.get("has_merged_cells", False),
                    "table_type": structure_info.get("table_type", "data_table"),
                },
            }

            logger.debug(f"提取表格结构: {len(headers)} 列, {len(data_rows)} 行")
            return structured_data

        except Exception as e:
            logger.error(f"表格结构提取失败: {e}")
            return {}

    def _clean_table_data(self, raw_data: List[List[str]]) -> List[List[str]]:
        """清理原始表格数据"""
        cleaned = []

        for row in raw_data:
            cleaned_row = []
            for cell in row:
                # 清理单元格内容
                if cell is None:
                    cleaned_cell = ""
                else:
                    cleaned_cell = str(cell).strip()
                    # 移除多余的空白字符
                    cleaned_cell = re.sub(r"\s+", " ", cleaned_cell)
                cleaned_row.append(cleaned_cell)

            # 只保留非空行
            if any(cell for cell in cleaned_row):
                cleaned.append(cleaned_row)

        return cleaned

    def _analyze_table_structure(self, data: List[List[str]]) -> Dict[str, Any]:
        """分析表格结构"""
        if not data:
            return {}

        structure = {
            "total_rows": len(data),
            "total_columns": max(len(row) for row in data) if data else 0,
            "has_header": True,  # 默认假设有标题行
            "has_merged_cells": False,
            "table_type": "data_table",
        }

        # 检测是否有标题行
        if len(data) > 1:
            first_row = data[0]
            second_row = data[1]

            # 如果第一行包含更多文本而第二行包含更多数字，可能有标题
            first_row_text_ratio = sum(
                1 for cell in first_row if self._is_text_cell(cell)
            ) / len(first_row)
            second_row_numeric_ratio = sum(
                1 for cell in second_row if self._is_numeric_cell(cell)
            ) / len(second_row)

            structure["has_header"] = (
                first_row_text_ratio > 0.5 and second_row_numeric_ratio > 0.3
            )

        # 检测合并单元格（通过空单元格模式）
        for row in data:
            if len(set(len(r) for r in data)) > 1:  # 行长度不一致
                structure["has_merged_cells"] = True
                break

        # 检测表格类型
        if structure["total_rows"] <= 2:
            structure["table_type"] = "simple_table"
        elif self._is_financial_table(data):
            structure["table_type"] = "financial_table"
        elif self._is_comparison_table(data):
            structure["table_type"] = "comparison_table"

        return structure

    def _extract_headers(
        self, data: List[List[str]], structure: Dict[str, Any]
    ) -> List[str]:
        """提取表格标题"""
        if not data:
            return []

        if structure.get("has_header", True) and len(data) > 0:
            headers = data[0]
        else:
            # 生成默认列名
            max_cols = max(len(row) for row in data) if data else 0
            headers = [f"Column_{i+1}" for i in range(max_cols)]

        # 清理和标准化标题
        cleaned_headers = []
        for i, header in enumerate(headers):
            if not header or header.strip() == "":
                cleaned_headers.append(f"Column_{i+1}")
            else:
                # 清理标题文本
                clean_header = re.sub(r"[^\w\s\u4e00-\u9fff]", "", header.strip())
                clean_header = re.sub(r"\s+", "_", clean_header)
                cleaned_headers.append(clean_header or f"Column_{i+1}")

        return cleaned_headers

    def _extract_data_rows(
        self, data: List[List[str]], structure: Dict[str, Any], headers: List[str]
    ) -> List[Dict[str, str]]:
        """提取数据行"""
        if not data:
            return []

        start_row = 1 if structure.get("has_header", True) else 0
        data_rows = []

        for row_data in data[start_row:]:
            row_dict = {}
            for i, cell in enumerate(row_data):
                header = headers[i] if i < len(headers) else f"Column_{i+1}"
                row_dict[header] = cell

            # 填充缺失的列
            for header in headers:
                if header not in row_dict:
                    row_dict[header] = ""

            data_rows.append(row_dict)

        return data_rows

    def _detect_column_types(
        self, data_rows: List[Dict[str, str]], headers: List[str]
    ) -> Dict[str, str]:
        """检测列数据类型"""
        column_types = {}

        for header in headers:
            values = [
                row.get(header, "") for row in data_rows if row.get(header, "").strip()
            ]

            if not values:
                column_types[header] = "empty"
                continue

            # 检测数值类型
            numeric_count = sum(1 for v in values if self._is_numeric_cell(v))
            date_count = sum(1 for v in values if self._is_date_cell(v))

            if numeric_count / len(values) > 0.8:
                column_types[header] = "numeric"
            elif date_count / len(values) > 0.6:
                column_types[header] = "date"
            else:
                column_types[header] = "text"

        return column_types

    def _is_text_cell(self, cell: str) -> bool:
        """判断单元格是否为文本"""
        if not cell or not cell.strip():
            return False
        return not self._is_numeric_cell(cell) and not self._is_date_cell(cell)

    def _is_numeric_cell(self, cell: str) -> bool:
        """判断单元格是否为数值"""
        if not cell or not cell.strip():
            return False

        # 移除常见的数值格式字符
        cleaned = re.sub(r"[,\s%$￥€£¥]", "", cell.strip())

        try:
            float(cleaned)
            return True
        except ValueError:
            return False

    def _is_date_cell(self, cell: str) -> bool:
        """判断单元格是否为日期"""
        if not cell or not cell.strip():
            return False

        date_patterns = [
            r"\d{4}[-/]\d{1,2}[-/]\d{1,2}",  # YYYY-MM-DD or YYYY/MM/DD
            r"\d{1,2}[-/]\d{1,2}[-/]\d{4}",  # MM-DD-YYYY or MM/DD/YYYY
            r"\d{4}年\d{1,2}月\d{1,2}日",  # Chinese date format
            r"\d{1,2}月\d{1,2}日",  # Chinese month-day format
        ]

        return any(re.search(pattern, cell.strip()) for pattern in date_patterns)

    def _is_financial_table(self, data: List[List[str]]) -> bool:
        """判断是否为财务表格"""
        if len(data) < 2:
            return False

        # 检查是否包含财务相关关键词
        financial_keywords = [
            "收入",
            "支出",
            "利润",
            "成本",
            "资产",
            "负债",
            "现金流",
            "revenue",
            "expense",
            "profit",
            "cost",
            "asset",
            "liability",
            "cash",
            "金额",
            "amount",
            "价格",
            "price",
            "总计",
            "total",
            "合计",
            "sum",
        ]

        all_text = " ".join(" ".join(row) for row in data[:3])  # 检查前3行
        return any(keyword in all_text.lower() for keyword in financial_keywords)

    def _is_comparison_table(self, data: List[List[str]]) -> bool:
        """判断是否为对比表格"""
        if len(data) < 2 or len(data[0]) < 3:
            return False

        # 检查是否有对比性质的列标题
        comparison_keywords = [
            "vs",
            "对比",
            "比较",
            "before",
            "after",
            "之前",
            "之后",
            "old",
            "new",
            "旧",
            "新",
            "上期",
            "本期",
            "去年",
            "今年",
        ]

        headers_text = " ".join(data[0]).lower()
        return any(keyword in headers_text for keyword in comparison_keywords)

    def convert_to_json(
        self, structured_data: Dict[str, Any], pretty: bool = True
    ) -> str:
        """
        将结构化表格数据转换为JSON格式

        Args:
            structured_data: 结构化表格数据
            pretty: 是否格式化输出

        Returns:
            JSON格式字符串
        """
        try:
            if pretty:
                return json.dumps(structured_data, ensure_ascii=False, indent=2)
            else:
                return json.dumps(structured_data, ensure_ascii=False)
        except Exception as e:
            logger.error(f"JSON转换失败: {e}")
            return "{}"

    def convert_to_csv(self, structured_data: Dict[str, Any]) -> str:
        """
        将结构化表格数据转换为CSV格式

        Args:
            structured_data: 结构化表格数据

        Returns:
            CSV格式字符串
        """
        try:
            if (
                not structured_data
                or "headers" not in structured_data
                or "rows" not in structured_data
            ):
                return ""

            output = io.StringIO()
            writer = csv.writer(output)

            # 写入标题行
            headers = structured_data["headers"]
            writer.writerow(headers)

            # 写入数据行
            for row in structured_data["rows"]:
                row_values = [row.get(header, "") for header in headers]
                writer.writerow(row_values)

            return output.getvalue()

        except Exception as e:
            logger.error(f"CSV转换失败: {e}")
            return ""

    def convert_to_dataframe(
        self, structured_data: Dict[str, Any]
    ) -> Optional[pd.DataFrame]:
        """
        将结构化表格数据转换为pandas DataFrame

        Args:
            structured_data: 结构化表格数据

        Returns:
            pandas DataFrame对象
        """
        try:
            if (
                not structured_data
                or "headers" not in structured_data
                or "rows" not in structured_data
            ):
                return None

            # 创建DataFrame
            df = pd.DataFrame(structured_data["rows"])

            # 确保列顺序
            if structured_data["headers"]:
                df = df.reindex(columns=structured_data["headers"])

            # 根据检测到的数据类型转换列类型
            if "column_types" in structured_data:
                for column, dtype in structured_data["column_types"].items():
                    if column in df.columns:
                        if dtype == "numeric":
                            df[column] = pd.to_numeric(df[column], errors="coerce")
                        elif dtype == "date":
                            df[column] = pd.to_datetime(df[column], errors="coerce")

            return df

        except Exception as e:
            logger.error(f"DataFrame转换失败: {e}")
            return None

    def generate_table_summary(self, structured_data: Dict[str, Any]) -> str:
        """
        生成表格摘要信息

        Args:
            structured_data: 结构化表格数据

        Returns:
            表格摘要文本
        """
        if not structured_data:
            return "空表格"

        try:
            summary_parts = []

            # 基本信息
            rows = structured_data.get("total_rows", 0)
            cols = structured_data.get("total_columns", 0)
            summary_parts.append(f"表格包含 {rows} 行 {cols} 列数据")

            # 表格类型
            table_type = structured_data.get("metadata", {}).get(
                "table_type", "data_table"
            )
            type_names = {
                "data_table": "数据表格",
                "financial_table": "财务表格",
                "comparison_table": "对比表格",
                "simple_table": "简单表格",
            }
            summary_parts.append(f"表格类型: {type_names.get(table_type, '数据表格')}")

            # 列信息
            if "headers" in structured_data and structured_data["headers"]:
                headers = structured_data["headers"][:5]  # 只显示前5列
                headers_text = "、".join(headers)
                if len(structured_data["headers"]) > 5:
                    headers_text += "等"
                summary_parts.append(f"主要列: {headers_text}")

            # 数据类型分布
            if "column_types" in structured_data:
                type_counts = {}
                for dtype in structured_data["column_types"].values():
                    type_counts[dtype] = type_counts.get(dtype, 0) + 1

                type_desc = []
                for dtype, count in type_counts.items():
                    type_names = {
                        "numeric": "数值型",
                        "text": "文本型",
                        "date": "日期型",
                        "empty": "空列",
                    }
                    type_desc.append(f"{type_names.get(dtype, dtype)}{count}列")

                if type_desc:
                    summary_parts.append(f"数据类型: {', '.join(type_desc)}")

            return "；".join(summary_parts)

        except Exception as e:
            logger.error(f"生成表格摘要失败: {e}")
            return "表格摘要生成失败"

    def extract_table_relationships(
        self, structured_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        分析表格中的数据关系

        Args:
            structured_data: 结构化表格数据

        Returns:
            数据关系分析结果
        """
        relationships = {
            "correlations": {},
            "totals": {},
            "patterns": [],
            "anomalies": [],
        }

        try:
            if not structured_data or "rows" not in structured_data:
                return relationships

            df = self.convert_to_dataframe(structured_data)
            if df is None or df.empty:
                return relationships

            # 分析数值列之间的相关性
            numeric_columns = df.select_dtypes(include=["number"]).columns
            if len(numeric_columns) > 1:
                corr_matrix = df[numeric_columns].corr()
                for i, col1 in enumerate(numeric_columns):
                    for j, col2 in enumerate(numeric_columns):
                        if i < j:  # 避免重复
                            corr_value = corr_matrix.loc[col1, col2]
                            if not pd.isna(corr_value) and abs(corr_value) > 0.5:
                                relationships["correlations"][f"{col1}_vs_{col2}"] = (
                                    float(corr_value)
                                )

            # 检测总计行
            for col in numeric_columns:
                col_sum = df[col].sum()
                last_value = df[col].iloc[-1] if len(df) > 0 else 0
                if abs(last_value - col_sum + last_value) < 0.01:  # 最后一行可能是总计
                    relationships["totals"][col] = float(col_sum)

            # 检测数据模式
            for col in df.columns:
                if df[col].dtype == "object":  # 文本列
                    value_counts = df[col].value_counts()
                    if len(value_counts) < len(df) * 0.5:  # 重复值较多
                        relationships["patterns"].append(
                            {
                                "column": col,
                                "pattern": "repeated_values",
                                "top_values": value_counts.head(3).to_dict(),
                            }
                        )

            # 检测异常值
            for col in numeric_columns:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR

                outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)][col]
                if len(outliers) > 0:
                    relationships["anomalies"].append(
                        {
                            "column": col,
                            "outlier_count": len(outliers),
                            "outlier_values": outliers.tolist()[
                                :5
                            ],  # 只保留前5个异常值
                        }
                    )

        except Exception as e:
            logger.error(f"表格关系分析失败: {e}")

        return relationships


# 全局表格处理器实例
table_processor = TableProcessor()


def get_table_processor() -> TableProcessor:
    """
    获取全局表格处理器实例

    Returns:
        TableProcessor实例
    """
    return table_processor
