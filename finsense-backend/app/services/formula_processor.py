"""
数学公式处理服务模块
提供数学公式识别、LaTeX转换、公式解析等功能
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)


class FormulaProcessor:
    """数学公式处理器，提供公式识别和转换功能"""

    def __init__(self):
        """初始化公式处理器"""
        self.math_symbols = self._init_math_symbols()
        self.greek_letters = self._init_greek_letters()
        self.function_patterns = self._init_function_patterns()
        self.operator_mappings = self._init_operator_mappings()

    def _init_math_symbols(self) -> Dict[str, str]:
        """初始化数学符号映射"""
        return {
            # 基本运算符
            "×": "\\times",
            "÷": "\\div",
            "±": "\\pm",
            "∓": "\\mp",
            # 关系符号
            "≈": "\\approx",
            "≠": "\\neq",
            "≤": "\\leq",
            "≥": "\\geq",
            "∝": "\\propto",
            "∈": "\\in",
            "∉": "\\notin",
            "⊂": "\\subset",
            "⊃": "\\supset",
            "⊆": "\\subseteq",
            "⊇": "\\supseteq",
            "∪": "\\cup",
            "∩": "\\cap",
            # 特殊符号
            "∞": "\\infty",
            "∂": "\\partial",
            "∇": "\\nabla",
            "∆": "\\Delta",
            "∴": "\\therefore",
            "∵": "\\because",
            "√": "\\sqrt",
            # 积分和求和
            "∫": "\\int",
            "∬": "\\iint",
            "∭": "\\iiint",
            "∮": "\\oint",
            "∑": "\\sum",
            "∏": "\\prod",
            "∐": "\\coprod",
            # 箭头
            "→": "\\rightarrow",
            "←": "\\leftarrow",
            "↔": "\\leftrightarrow",
            "⇒": "\\Rightarrow",
            "⇐": "\\Leftarrow",
            "⇔": "\\Leftrightarrow",
        }

    def _init_greek_letters(self) -> Dict[str, str]:
        """初始化希腊字母映射"""
        return {
            # 小写希腊字母
            "α": "\\alpha",
            "β": "\\beta",
            "γ": "\\gamma",
            "δ": "\\delta",
            "ε": "\\epsilon",
            "ζ": "\\zeta",
            "η": "\\eta",
            "θ": "\\theta",
            "ι": "\\iota",
            "κ": "\\kappa",
            "λ": "\\lambda",
            "μ": "\\mu",
            "ν": "\\nu",
            "ξ": "\\xi",
            "ο": "\\omicron",
            "π": "\\pi",
            "ρ": "\\rho",
            "σ": "\\sigma",
            "τ": "\\tau",
            "υ": "\\upsilon",
            "φ": "\\phi",
            "χ": "\\chi",
            "ψ": "\\psi",
            "ω": "\\omega",
            # 大写希腊字母
            "Α": "\\Alpha",
            "Β": "\\Beta",
            "Γ": "\\Gamma",
            "Δ": "\\Delta",
            "Ε": "\\Epsilon",
            "Ζ": "\\Zeta",
            "Η": "\\Eta",
            "Θ": "\\Theta",
            "Ι": "\\Iota",
            "Κ": "\\Kappa",
            "Λ": "\\Lambda",
            "Μ": "\\Mu",
            "Ν": "\\Nu",
            "Ξ": "\\Xi",
            "Ο": "\\Omicron",
            "Π": "\\Pi",
            "Ρ": "\\Rho",
            "Σ": "\\Sigma",
            "Τ": "\\Tau",
            "Υ": "\\Upsilon",
            "Φ": "\\Phi",
            "Χ": "\\Chi",
            "Ψ": "\\Psi",
            "Ω": "\\Omega",
        }

    def _init_function_patterns(self) -> List[Dict[str, str]]:
        """初始化函数模式"""
        return [
            {"pattern": r"\bsin\b", "latex": r"\sin"},
            {"pattern": r"\bcos\b", "latex": r"\cos"},
            {"pattern": r"\btan\b", "latex": r"\tan"},
            {"pattern": r"\bcot\b", "latex": r"\cot"},
            {"pattern": r"\bsec\b", "latex": r"\sec"},
            {"pattern": r"\bcsc\b", "latex": r"\csc"},
            {"pattern": r"\barcsin\b", "latex": r"\arcsin"},
            {"pattern": r"\barccos\b", "latex": r"\arccos"},
            {"pattern": r"\barctan\b", "latex": r"\arctan"},
            {"pattern": r"\bsinh\b", "latex": r"\sinh"},
            {"pattern": r"\bcosh\b", "latex": r"\cosh"},
            {"pattern": r"\btanh\b", "latex": r"\tanh"},
            {"pattern": r"\bln\b", "latex": r"\ln"},
            {"pattern": r"\blog\b", "latex": r"\log"},
            {"pattern": r"\bexp\b", "latex": r"\exp"},
            {"pattern": r"\bmax\b", "latex": r"\max"},
            {"pattern": r"\bmin\b", "latex": r"\min"},
            {"pattern": r"\bsup\b", "latex": r"\sup"},
            {"pattern": r"\binf\b", "latex": r"\inf"},
            {"pattern": r"\blim\b", "latex": r"\lim"},
            {"pattern": r"\bdet\b", "latex": r"\det"},
            {"pattern": r"\bdim\b", "latex": r"\dim"},
            {"pattern": r"\bgcd\b", "latex": r"\gcd"},
            {"pattern": r"\blcm\b", "latex": r"\text{lcm}"},
        ]

    def _init_operator_mappings(self) -> Dict[str, str]:
        """初始化运算符映射"""
        return {
            "**": "^",  # 指数运算符
            "//": "/",  # 整除转为普通除法
            "sqrt": "\\sqrt",
            "cbrt": "\\sqrt[3]",
            "abs": "|",
        }

    def detect_formulas_in_text(self, text: str) -> List[Dict[str, Any]]:
        """
        在文本中检测数学公式

        Args:
            text: 输入文本

        Returns:
            检测到的公式列表，每个公式包含位置和内容信息
        """
        formulas = []

        try:
            # 方法1: 检测LaTeX格式的公式
            latex_formulas = self._detect_latex_formulas(text)
            formulas.extend(latex_formulas)

            # 方法2: 检测数学符号密集的区域
            symbol_formulas = self._detect_symbol_based_formulas(text)
            formulas.extend(symbol_formulas)

            # 方法3: 检测函数调用模式
            function_formulas = self._detect_function_formulas(text)
            formulas.extend(function_formulas)

            # 方法4: 检测等式模式
            equation_formulas = self._detect_equation_patterns(text)
            formulas.extend(equation_formulas)

            # 去重和排序
            formulas = self._deduplicate_formulas(formulas)
            formulas.sort(key=lambda x: x.get("start_pos", 0))

            logger.debug(f"在文本中检测到 {len(formulas)} 个公式")
            return formulas

        except Exception as e:
            logger.error(f"公式检测失败: {e}")
            return []

    def _detect_latex_formulas(self, text: str) -> List[Dict[str, Any]]:
        """检测LaTeX格式的公式"""
        formulas = []

        # 检测行内公式 $...$
        inline_pattern = r"\$([^$]+)\$"
        for match in re.finditer(inline_pattern, text):
            formulas.append(
                {
                    "content": match.group(1),
                    "latex_content": match.group(1),
                    "start_pos": match.start(),
                    "end_pos": match.end(),
                    "type": "inline_latex",
                    "confidence": 0.9,
                }
            )

        # 检测块级公式 $$...$$
        block_pattern = r"\$\$([^$]+)\$\$"
        for match in re.finditer(block_pattern, text):
            formulas.append(
                {
                    "content": match.group(1),
                    "latex_content": match.group(1),
                    "start_pos": match.start(),
                    "end_pos": match.end(),
                    "type": "block_latex",
                    "confidence": 0.95,
                }
            )

        # 检测LaTeX环境
        env_patterns = [
            r"\\begin\{equation\}(.*?)\\end\{equation\}",
            r"\\begin\{align\}(.*?)\\end\{align\}",
            r"\\begin\{gather\}(.*?)\\end\{gather\}",
            r"\\begin\{multline\}(.*?)\\end\{multline\}",
        ]

        for pattern in env_patterns:
            for match in re.finditer(pattern, text, re.DOTALL):
                formulas.append(
                    {
                        "content": match.group(1).strip(),
                        "latex_content": match.group(1).strip(),
                        "start_pos": match.start(),
                        "end_pos": match.end(),
                        "type": "latex_environment",
                        "confidence": 0.95,
                    }
                )

        return formulas

    def _detect_symbol_based_formulas(self, text: str) -> List[Dict[str, Any]]:
        """基于数学符号检测公式"""
        formulas = []

        # 查找包含多个数学符号的文本段
        math_symbol_chars = set(self.math_symbols.keys()) | set(
            self.greek_letters.keys()
        )

        # 使用滑动窗口检测符号密集区域
        window_size = 50
        for i in range(0, len(text) - window_size + 1, 10):
            window = text[i : i + window_size]
            symbol_count = sum(1 for char in window if char in math_symbol_chars)

            if symbol_count >= 3:  # 至少包含3个数学符号
                # 扩展窗口以包含完整的表达式
                start = max(0, i - 20)
                end = min(len(text), i + window_size + 20)

                # 寻找表达式边界
                expr_start, expr_end = self._find_expression_boundaries(
                    text, start, end
                )

                if expr_end > expr_start:
                    content = text[expr_start:expr_end].strip()
                    if len(content) > 5:  # 过滤过短的内容
                        formulas.append(
                            {
                                "content": content,
                                "latex_content": self.convert_to_latex(content),
                                "start_pos": expr_start,
                                "end_pos": expr_end,
                                "type": "symbol_based",
                                "confidence": min(0.8, symbol_count / 10),
                            }
                        )

        return formulas

    def _detect_function_formulas(self, text: str) -> List[Dict[str, Any]]:
        """检测函数调用模式的公式"""
        formulas = []

        # 数学函数模式
        function_pattern = r"([a-zA-Z]+)\s*\([^)]+\)\s*[=≈≠<>≤≥]?[^a-zA-Z\s]*"

        for match in re.finditer(function_pattern, text):
            func_name = match.group(1).lower()

            # 检查是否为数学函数
            if any(
                func_name in pattern["pattern"] for pattern in self.function_patterns
            ):
                content = match.group(0).strip()
                formulas.append(
                    {
                        "content": content,
                        "latex_content": self.convert_to_latex(content),
                        "start_pos": match.start(),
                        "end_pos": match.end(),
                        "type": "function_call",
                        "confidence": 0.7,
                    }
                )

        return formulas

    def _detect_equation_patterns(self, text: str) -> List[Dict[str, Any]]:
        """检测等式模式"""
        formulas = []

        # 等式模式
        equation_patterns = [
            r"[a-zA-Z_][a-zA-Z0-9_]*\s*[=≈]\s*[^=\n]{3,}",  # 变量赋值
            r"[^=\n]{3,}\s*[=≈]\s*[^=\n]{3,}",  # 一般等式
            r"[a-zA-Z_][a-zA-Z0-9_]*\s*[<>≤≥≠]\s*[^<>\n]{2,}",  # 不等式
        ]

        for pattern in equation_patterns:
            for match in re.finditer(pattern, text):
                content = match.group(0).strip()

                # 过滤明显不是数学公式的内容
                if self._is_likely_formula(content):
                    formulas.append(
                        {
                            "content": content,
                            "latex_content": self.convert_to_latex(content),
                            "start_pos": match.start(),
                            "end_pos": match.end(),
                            "type": "equation",
                            "confidence": 0.6,
                        }
                    )

        return formulas

    def _find_expression_boundaries(
        self, text: str, start: int, end: int
    ) -> Tuple[int, int]:
        """寻找数学表达式的边界"""
        # 向前寻找表达式开始
        expr_start = start
        for i in range(start, -1, -1):
            char = text[i]
            if char in " \t\n.,;:!?":
                expr_start = i + 1
                break
            elif char.isalpha() and i > 0 and text[i - 1] in " \t\n":
                expr_start = i
                break

        # 向后寻找表达式结束
        expr_end = end
        for i in range(end, len(text)):
            char = text[i]
            if char in " \t\n.,;:!?":
                expr_end = i
                break
            elif char.isalpha() and i < len(text) - 1 and text[i + 1] in " \t\n":
                expr_end = i + 1
                break

        return expr_start, expr_end

    def _is_likely_formula(self, content: str) -> bool:
        """判断内容是否可能是数学公式"""
        # 检查是否包含数学符号
        math_chars = set(self.math_symbols.keys()) | set(self.greek_letters.keys())
        has_math_symbols = any(char in math_chars for char in content)

        # 检查是否包含数字和运算符
        has_numbers = any(char.isdigit() for char in content)
        has_operators = any(
            op in content for op in ["+", "-", "*", "/", "^", "=", "<", ">"]
        )

        # 检查是否包含变量（单个字母）
        has_variables = bool(re.search(r"\b[a-zA-Z]\b", content))

        # 检查是否包含函数调用
        has_functions = any(
            func["pattern"] in content.lower() for func in self.function_patterns
        )

        # 综合判断
        score = 0
        if has_math_symbols:
            score += 3
        if has_numbers and has_operators:
            score += 2
        if has_variables:
            score += 1
        if has_functions:
            score += 2

        return score >= 3

    def _deduplicate_formulas(
        self, formulas: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """去除重复的公式"""
        seen = set()
        unique_formulas = []

        for formula in formulas:
            # 使用内容和位置作为去重标准
            key = (formula["content"].strip(), formula.get("start_pos", 0))
            if key not in seen:
                seen.add(key)
                unique_formulas.append(formula)

        return unique_formulas

    def convert_to_latex(self, formula_text: str) -> str:
        """
        将文本格式的数学公式转换为LaTeX格式

        Args:
            formula_text: 原始公式文本

        Returns:
            LaTeX格式的公式
        """
        try:
            latex = formula_text.strip()

            # 1. 替换数学符号
            for symbol, latex_symbol in self.math_symbols.items():
                latex = latex.replace(symbol, latex_symbol)

            # 2. 替换希腊字母
            for letter, latex_letter in self.greek_letters.items():
                latex = latex.replace(letter, latex_letter)

            # 3. 替换数学函数
            for func_info in self.function_patterns:
                try:
                    pattern = func_info["pattern"]
                    latex_func = func_info["latex"]
                    latex = re.sub(pattern, latex_func, latex)
                except re.error as e:
                    logger.debug(f"Regex pattern error for {pattern}: {e}")
                    continue

            # 4. 处理上下标
            latex = self._convert_superscripts_subscripts(latex)

            # 5. 处理分数
            latex = self._convert_fractions(latex)

            # 6. 处理根号
            latex = self._convert_roots(latex)

            # 7. 处理括号
            latex = self._convert_brackets(latex)

            # 8. 处理积分和求和的上下限
            latex = self._convert_limits(latex)

            # 9. 清理多余的空格
            latex = re.sub(r"\s+", " ", latex).strip()

            return latex

        except Exception as e:
            logger.error(f"LaTeX转换失败: {e}")
            return formula_text

    def _convert_superscripts_subscripts(self, latex: str) -> str:
        """转换上下标"""
        # 处理上标 (^)
        latex = re.sub(r"\^([a-zA-Z0-9])", r"^{\1}", latex)
        latex = re.sub(r"\^([a-zA-Z0-9]+)", r"^{\1}", latex)

        # 处理下标 (_)
        latex = re.sub(r"_([a-zA-Z0-9])", r"_{\1}", latex)
        latex = re.sub(r"_([a-zA-Z0-9]+)", r"_{\1}", latex)

        # 处理复杂的上下标组合
        latex = re.sub(r"([a-zA-Z])\^([0-9]+)_([0-9]+)", r"\1^{\2}_{\3}", latex)
        latex = re.sub(r"([a-zA-Z])_([0-9]+)\^([0-9]+)", r"\1_{\2}^{\3}", latex)

        return latex

    def _convert_fractions(self, latex: str) -> str:
        """转换分数"""
        # 简单分数 a/b -> \frac{a}{b}
        fraction_pattern = r"([a-zA-Z0-9\\\{\}]+)/([a-zA-Z0-9\\\{\}]+)"

        def replace_fraction(match):
            numerator = match.group(1)
            denominator = match.group(2)
            return f"\\frac{{{numerator}}}{{{denominator}}}"

        latex = re.sub(fraction_pattern, replace_fraction, latex)

        return latex

    def _convert_roots(self, latex: str) -> str:
        """转换根号"""
        # sqrt(x) -> \sqrt{x}
        latex = re.sub(r"sqrt\(([^)]+)\)", r"\\sqrt{\1}", latex)

        # cbrt(x) -> \sqrt[3]{x}
        latex = re.sub(r"cbrt\(([^)]+)\)", r"\\sqrt[3]{\1}", latex)

        # nthroot(n,x) -> \sqrt[n]{x}
        latex = re.sub(r"nthroot\(([^,]+),([^)]+)\)", r"\\sqrt[\1]{\2}", latex)

        return latex

    def _convert_brackets(self, latex: str) -> str:
        """转换括号"""
        # 自动调整括号大小
        latex = re.sub(r"\(([^)]*\\frac[^)]*)\)", r"\\left(\1\\right)", latex)
        latex = re.sub(r"\(([^)]*\\sqrt[^)]*)\)", r"\\left(\1\\right)", latex)

        return latex

    def _convert_limits(self, latex: str) -> str:
        """转换积分和求和的上下限"""
        # 求和的上下限 sum(i=1,n) -> \sum_{i=1}^{n}
        latex = re.sub(
            r"\\sum\(([^=]+)=([^,]+),([^)]+)\)", r"\\sum_{\1=\2}^{\3}", latex
        )

        # 积分的上下限 int(a,b) -> \int_{a}^{b}
        latex = re.sub(r"\\int\(([^,]+),([^)]+)\)", r"\\int_{\1}^{\2}", latex)

        # 极限 lim(x->a) -> \lim_{x \to a}
        latex = re.sub(r"\\lim\(([^-]+)->([^)]+)\)", r"\\lim_{\1 \\to \2}", latex)

        return latex

    def generate_formula_description(self, latex_formula: str) -> str:
        """
        为LaTeX公式生成自然语言描述

        Args:
            latex_formula: LaTeX格式的公式

        Returns:
            公式的自然语言描述
        """
        try:
            description_parts = []

            # 基本描述
            if "=" in latex_formula:
                description_parts.append("等式")
            elif any(
                op in latex_formula for op in ["<", ">", "\\leq", "\\geq", "\\neq"]
            ):
                description_parts.append("不等式")
            else:
                description_parts.append("数学表达式")

            # 检测特殊结构
            if "\\frac" in latex_formula:
                description_parts.append("包含分数")

            if "\\sqrt" in latex_formula:
                description_parts.append("包含根号")

            if any(
                func in latex_formula
                for func in ["\\sin", "\\cos", "\\tan", "\\log", "\\ln"]
            ):
                description_parts.append("包含函数")

            if "\\int" in latex_formula:
                description_parts.append("包含积分")

            if "\\sum" in latex_formula:
                description_parts.append("包含求和")

            if "\\prod" in latex_formula:
                description_parts.append("包含乘积")

            # 检测变量
            variables = re.findall(r"\\?([a-zA-Z])(?![a-zA-Z])", latex_formula)
            if variables:
                unique_vars = list(set(variables))[:5]  # 最多显示5个变量
                if len(unique_vars) <= 3:
                    description_parts.append(f"变量: {', '.join(unique_vars)}")
                else:
                    description_parts.append(f"包含多个变量")

            # 检测希腊字母
            greek_found = []
            for letter, latex_letter in self.greek_letters.items():
                if latex_letter in latex_formula:
                    greek_found.append(letter)

            if greek_found:
                if len(greek_found) <= 3:
                    description_parts.append(f"希腊字母: {', '.join(greek_found[:3])}")
                else:
                    description_parts.append("包含希腊字母")

            # 组合描述
            if description_parts:
                return "，".join(description_parts)
            else:
                return f"数学公式: {latex_formula}"

        except Exception as e:
            logger.error(f"公式描述生成失败: {e}")
            return f"数学公式: {latex_formula}"

    def extract_formula_components(self, latex_formula: str) -> Dict[str, Any]:
        """
        提取公式的组成部分

        Args:
            latex_formula: LaTeX格式的公式

        Returns:
            公式组成部分的分析结果
        """
        components = {
            "variables": [],
            "constants": [],
            "operators": [],
            "functions": [],
            "greek_letters": [],
            "special_structures": [],
        }

        try:
            # 提取变量（单个字母）
            variables = re.findall(r"(?<!\\)([a-zA-Z])(?![a-zA-Z])", latex_formula)
            components["variables"] = list(set(variables))

            # 提取数字常量
            constants = re.findall(r"\b(\d+(?:\.\d+)?)\b", latex_formula)
            components["constants"] = list(set(constants))

            # 提取运算符
            operators = []
            for symbol, latex_symbol in self.math_symbols.items():
                if latex_symbol in latex_formula:
                    operators.append(symbol)
            components["operators"] = operators

            # 提取函数
            functions = []
            for func_info in self.function_patterns:
                if func_info["latex"] in latex_formula:
                    func_name = func_info["latex"].replace("\\", "")
                    functions.append(func_name)
            components["functions"] = functions

            # 提取希腊字母
            greek_letters = []
            for letter, latex_letter in self.greek_letters.items():
                if latex_letter in latex_formula:
                    greek_letters.append(letter)
            components["greek_letters"] = greek_letters

            # 检测特殊结构
            special_structures = []
            if "\\frac" in latex_formula:
                special_structures.append("fraction")
            if "\\sqrt" in latex_formula:
                special_structures.append("root")
            if "\\int" in latex_formula:
                special_structures.append("integral")
            if "\\sum" in latex_formula:
                special_structures.append("summation")
            if "\\prod" in latex_formula:
                special_structures.append("product")
            if re.search(r"\^{[^}]+}", latex_formula):
                special_structures.append("superscript")
            if re.search(r"_{[^}]+}", latex_formula):
                special_structures.append("subscript")

            components["special_structures"] = special_structures

        except Exception as e:
            logger.error(f"公式组件提取失败: {e}")

        return components

    def validate_latex_syntax(self, latex_formula: str) -> Dict[str, Any]:
        """
        验证LaTeX公式语法

        Args:
            latex_formula: LaTeX格式的公式

        Returns:
            验证结果，包含是否有效和错误信息
        """
        validation_result = {"is_valid": True, "errors": [], "warnings": []}

        try:
            # 检查括号匹配
            brackets = {"(": ")", "[": "]", "{": "}"}
            stack = []

            for i, char in enumerate(latex_formula):
                if char in brackets:
                    stack.append((char, i))
                elif char in brackets.values():
                    if not stack:
                        validation_result["errors"].append(
                            f"位置 {i}: 未匹配的右括号 '{char}'"
                        )
                        validation_result["is_valid"] = False
                    else:
                        left_bracket, left_pos = stack.pop()
                        if brackets[left_bracket] != char:
                            validation_result["errors"].append(
                                f"位置 {left_pos}-{i}: 括号不匹配 '{left_bracket}' 和 '{char}'"
                            )
                            validation_result["is_valid"] = False

            if stack:
                for bracket, pos in stack:
                    validation_result["errors"].append(
                        f"位置 {pos}: 未匹配的左括号 '{bracket}'"
                    )
                    validation_result["is_valid"] = False

            # 检查LaTeX命令格式
            latex_commands = re.findall(r"\\[a-zA-Z]+", latex_formula)
            valid_commands = set()

            # 收集所有有效的LaTeX命令
            valid_commands.update(self.math_symbols.values())
            valid_commands.update(self.greek_letters.values())
            valid_commands.update(func["latex"] for func in self.function_patterns)
            valid_commands.update(
                [
                    "\\frac",
                    "\\sqrt",
                    "\\left",
                    "\\right",
                    "\\begin",
                    "\\end",
                    "\\text",
                    "\\mathrm",
                    "\\mathbf",
                    "\\mathit",
                    "\\mathcal",
                ]
            )

            for cmd in latex_commands:
                if cmd not in valid_commands:
                    validation_result["warnings"].append(f"未知的LaTeX命令: {cmd}")

            # 检查分数格式
            frac_pattern = r"\\frac\{([^}]*)\}\{([^}]*)\}"
            for match in re.finditer(frac_pattern, latex_formula):
                numerator = match.group(1)
                denominator = match.group(2)
                if not numerator.strip():
                    validation_result["warnings"].append("分数分子为空")
                if not denominator.strip():
                    validation_result["errors"].append("分数分母为空")
                    validation_result["is_valid"] = False

            # 检查根号格式
            sqrt_pattern = r"\\sqrt(?:\[([^\]]*)\])?\{([^}]*)\}"
            for match in re.finditer(sqrt_pattern, latex_formula):
                content = match.group(2)
                if not content.strip():
                    validation_result["warnings"].append("根号内容为空")

        except Exception as e:
            validation_result["errors"].append(f"语法验证过程中出错: {e}")
            validation_result["is_valid"] = False

        return validation_result


# 全局公式处理器实例
formula_processor = FormulaProcessor()


def get_formula_processor() -> FormulaProcessor:
    """
    获取全局公式处理器实例

    Returns:
        FormulaProcessor实例
    """
    return formula_processor
