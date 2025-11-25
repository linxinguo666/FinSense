"""
Enhanced chart detector using OpenCV + NumPy.
Detects chart regions (line/bar/pie/scatter) from an image file and returns
structured regions with improved accuracy using multiple detection strategies.

Soft dependency: if cv2 or numpy is not available, the detector reports unavailable.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore

    CV_AVAILABLE = True
except Exception:
    cv2 = None  # type: ignore
    np = None  # type: ignore
    CV_AVAILABLE = False


@dataclass
class DetectedRegion:
    bbox: Tuple[int, int, int, int]  # x, y, w, h
    type: str  # line_chart | bar_chart | pie_chart | scatter_chart | axis | legend | text_block | title
    confidence: float
    features: Optional[Dict] = None  # 额外的特征信息


class ChartDetector:
    """Enhanced heuristic-based chart detector with multiple detection strategies."""

    def __init__(self) -> None:
        self.available = CV_AVAILABLE
        if not self.available:
            logger.warning("OpenCV/NumPy unavailable; ChartDetector disabled")
        else:
            logger.info("ChartDetector initialized successfully with OpenCV")

    def is_available(self) -> bool:
        return self.available

    def detect(self, image_path: str) -> List[DetectedRegion]:
        """
        检测图像中的图表区域
        
        使用多种策略组合：
        1. 颜色分析 - 检测彩色区域（图表通常有鲜艳颜色）
        2. 边缘和线条检测 - 检测坐标轴和框架
        3. 轮廓分析 - 检测图表主体区域
        4. 形状特征 - 识别特定图表类型（折线、柱状、饼图等）
        """
        if not self.available:
            return []
        try:
            img = cv2.imread(image_path)
            if img is None:
                logger.warning(f"Failed to read image: {image_path}")
                return []

            h, w = img.shape[:2]
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

            regions: List[DetectedRegion] = []

            # 策略1: 检测彩色区域（图表通常有鲜艳的颜色）
            chart_candidates = self._detect_colored_regions(img, hsv, gray)
            
            # 策略2: 检测带坐标轴的图表区域
            axis_charts = self._detect_axis_based_charts(img, gray)
            
            # 策略3: 检测特殊图表类型
            special_charts = self._detect_special_chart_types(img, gray, hsv)
            
            # 合并和过滤候选区域
            all_candidates = chart_candidates + axis_charts + special_charts
            regions = self._merge_and_filter_regions(all_candidates, w, h)

            # 兜底：若主检测过少，则扩大敏感度进行二次检测
            if len([r for r in regions if r.type in ("line_chart", "bar_chart", "pie_chart", "scatter_chart")]) == 0:
                more_regions = self._second_pass_relaxed(gray, hsv, img)
                if more_regions:
                    regions.extend(self._merge_and_filter_regions(more_regions, w, h))
            
            # 检测标题区域
            title_regions = self._detect_title_regions(gray, regions, w, h)
            regions.extend(title_regions)
            
            logger.info(f"Detected {len(regions)} chart regions in {image_path}")
            return regions
            
        except Exception as e:
            logger.error(f"Chart detection failed for {image_path}: {e}", exc_info=True)
            return []

    def _second_pass_relaxed(self, gray, hsv, img) -> List[DetectedRegion]:
        """二次放宽检测：
        - 降低彩色区域阈值
        - 降低直线检测阈值
        - 放宽饼图圆检测参数
        """
        regions: List[DetectedRegion] = []
        try:
            h, w = gray.shape[:2]

            # 放宽彩色区域
            try:
                saturation = hsv[:, :, 1]
                _, sat_mask = cv2.threshold(saturation, 20, 255, cv2.THRESH_BINARY)
                kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
                sat_mask = cv2.morphologyEx(sat_mask, cv2.MORPH_CLOSE, kernel)
                contours, _ = cv2.findContours(sat_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for contour in contours:
                    x, y, bw, bh = cv2.boundingRect(contour)
                    area = bw * bh
                    if area < 0.01 * w * h or area > 0.98 * w * h:
                        continue
                    aspect_ratio = max(bw, bh) / max(1, min(bw, bh))
                    if aspect_ratio > 12:
                        continue
                    regions.append(DetectedRegion((x, y, bw, bh), "chart_candidate", 0.45))
            except Exception:
                pass

            # 放宽坐标轴检测
            try:
                edges = cv2.Canny(gray, 40, 120)
                lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=int(min(w, h)*0.1), minLineLength=int(min(w, h)*0.1), maxLineGap=12)
                if lines is not None:
                    h_lines, v_lines = self._classify_lines(lines)
                    axis_regions = self._find_axis_structures(h_lines, v_lines, w, h)
                    for axis_box in axis_regions:
                        x, y, bw, bh = axis_box
                        regions.append(DetectedRegion((x, y, bw, bh), "line_chart", 0.5))
            except Exception:
                pass

            # 放宽圆检测
            try:
                circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.1, minDist=min(w,h)//5, param1=90, param2=25, minRadius=max(5, min(w,h)//12), maxRadius=min(w,h)//2)
                if circles is not None:
                    circles = np.rint(circles).astype(int)
                    for circle in circles[0, :]:
                        cx, cy, radius = int(circle[0]), int(circle[1]), int(circle[2])
                        if radius <= 0:
                            continue
                        x = int(max(0, cx - radius))
                        y = int(max(0, cy - radius))
                        bw = int(min(2 * radius, w - x))
                        bh = int(min(2 * radius, h - y))
                        regions.append(DetectedRegion((x, y, bw, bh), "pie_chart", 0.55))
            except Exception:
                pass

        except Exception:
            return regions

        return regions

    def _detect_colored_regions(self, img, hsv, gray) -> List[DetectedRegion]:
        """检测彩色区域 - 图表通常包含彩色元素"""
        h, w = img.shape[:2]
        regions = []
        
        try:
            # 计算饱和度（图表通常有较高饱和度）
            saturation = hsv[:, :, 1]
            
            # 创建高饱和度掩码
            _, sat_mask = cv2.threshold(saturation, 30, 255, cv2.THRESH_BINARY)
            
            # 形态学操作，连接彩色区域
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
            sat_mask = cv2.morphologyEx(sat_mask, cv2.MORPH_CLOSE, kernel)
            sat_mask = cv2.morphologyEx(sat_mask, cv2.MORPH_OPEN, kernel)
            
            # 查找轮廓
            contours, _ = cv2.findContours(sat_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                x, y, bw, bh = cv2.boundingRect(contour)
                area = bw * bh
                
                # 过滤太小或太大的区域
                if area < 0.05 * w * h or area > 0.95 * w * h:
                    continue
                
                # 检查纵横比（过于细长的可能不是图表）
                aspect_ratio = max(bw, bh) / max(1, min(bw, bh))
                if aspect_ratio > 5:
                    continue
                
                # 计算区域内的颜色多样性
                roi_hsv = hsv[y:y+bh, x:x+bw]
                color_diversity = self._calculate_color_diversity(roi_hsv)
                
                # 图表通常有多种颜色
                if color_diversity > 2:
                    confidence = min(0.8, 0.5 + color_diversity * 0.1)
                    regions.append(DetectedRegion(
                        (x, y, bw, bh), 
                        "chart_candidate",
                        confidence,
                        {"color_diversity": color_diversity}
                    ))
                    
        except Exception as e:
            logger.debug(f"Colored region detection error: {e}")
            
        return regions

    def _detect_axis_based_charts(self, img, gray) -> List[DetectedRegion]:
        """检测基于坐标轴的图表（折线图、柱状图、散点图等）"""
        h, w = gray.shape[:2]
        regions = []
        
        try:
            # 边缘检测
            edges = cv2.Canny(gray, 50, 150)
            
            # 霍夫直线检测
            lines = cv2.HoughLinesP(
                edges, 1, np.pi/180, 
                threshold=int(min(w, h) * 0.15),
                minLineLength=int(min(w, h) * 0.15),
                maxLineGap=10
            )
            
            if lines is None:
                return regions
            
            # 分类直线为水平和垂直
            h_lines, v_lines = self._classify_lines(lines)
            
            # 查找L型坐标轴结构
            axis_regions = self._find_axis_structures(h_lines, v_lines, w, h)
            
            for axis_box in axis_regions:
                x, y, bw, bh = axis_box
                
                # 分析区域内的特征
                roi_gray = gray[y:y+bh, x:x+bw]
                roi_edges = edges[y:y+bh, x:x+bw]
                
                # 计算特征
                features = self._analyze_chart_features(roi_gray, roi_edges)
                
                # 判断图表类型
                chart_type, confidence = self._classify_chart_type(features)
                
                regions.append(DetectedRegion(
                    (x, y, bw, bh),
                    chart_type,
                    confidence,
                    features
                ))
                
        except Exception as e:
            logger.debug(f"Axis-based detection error: {e}")
            
        return regions

    def _detect_special_chart_types(self, img, gray, hsv) -> List[DetectedRegion]:
        """检测特殊图表类型（饼图、环形图等）"""
        h, w = gray.shape[:2]
        regions = []
        
        try:
            # 饼图检测 - 使用霍夫圆检测
            circles = cv2.HoughCircles(
                gray, cv2.HOUGH_GRADIENT,
                dp=1.2,
                minDist=min(w, h) // 4,
                param1=100,
                param2=30,
                minRadius=min(w, h) // 10,
                maxRadius=min(w, h) // 2
            )
            
            if circles is not None:
                # 使用 int 避免 uint16 减法下溢
                circles = np.rint(circles).astype(int)
                for circle in circles[0, :]:
                    cx, cy, radius = int(circle[0]), int(circle[1]), int(circle[2])

                    # 基本校验与夹取，避免半径或坐标异常
                    if radius <= 0:
                        continue
                    radius = int(min(radius, min(w, h) // 2))
                    if cx < 0 or cy < 0 or cx >= w or cy >= h:
                        continue
                    
                    # 创建边界框（确保为 Python int）
                    x = int(max(0, cx - radius))
                    y = int(max(0, cy - radius))
                    bw = int(min(2 * radius, w - x))
                    bh = int(min(2 * radius, h - y))
                    
                    # 额外抑制误报：
                    # 1) 边界框需近似正方形
                    aspect = max(bw, bh) / max(1, min(bw, bh))
                    if aspect > 1.33:
                        continue

                    # 2) ROI 不应出现明显的轴线结构（避免将带圆点的散点/雷达误判为饼图）
                    roi_gray = gray[y:y+bh, x:x+bw]
                    if self._roi_has_axis_like_lines(roi_gray):
                        continue

                    # 3) 检查是否真的是饼图（有扇形分割）
                    roi_hsv = hsv[y:y+bh, x:x+bw]
                    has_sectors = self._check_pie_sectors(roi_hsv)
                    
                    if has_sectors:
                        confidence = 0.65  # 稍降置信度，给轴类图更高优先级
                        regions.append(DetectedRegion(
                            (x, y, bw, bh),
                            "pie_chart",
                            confidence,
                            {"center": (cx, cy), "radius": radius}
                        ))
                        
        except Exception as e:
            logger.debug(f"Special chart detection error: {e}")
            
        return regions

    def _classify_lines(self, lines) -> Tuple[List, List]:
        """将直线分类为水平线和垂直线"""
        h_lines = []
        v_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
            
            # 近似水平（0度或180度附近）
            if angle < 15 or angle > 165:
                h_lines.append((x1, y1, x2, y2))
            # 近似垂直（90度附近）
            elif 75 < angle < 105:
                v_lines.append((x1, y1, x2, y2))
                
        return h_lines, v_lines

    def _find_axis_structures(self, h_lines, v_lines, w, h) -> List[Tuple[int, int, int, int]]:
        """查找L型坐标轴结构"""
        axis_boxes = []
        
        if not h_lines or not v_lines:
            return axis_boxes
        
        # 查找底部水平线和左侧垂直线的组合
        for hline in h_lines:
            hx1, hy1, hx2, hy2 = hline
            hy = (hy1 + hy2) / 2
            
            # 只考虑下半部分的水平线
            if hy < h * 0.3:
                continue
                
            for vline in v_lines:
                vx1, vy1, vx2, vy2 = vline
                vx = (vx1 + vx2) / 2
                
                # 只考虑左半部分的垂直线
                if vx > w * 0.7:
                    continue
                
                # 检查是否形成L型（交点附近）
                if abs(vx - min(hx1, hx2)) < w * 0.1 and abs(hy - max(vy1, vy2)) < h * 0.1:
                    # 构建图表区域框
                    x = int(vx)
                    y = int(min(vy1, vy2))
                    bw = int(max(hx1, hx2) - x)
                    bh = int(hy - y)
                    
                    # 验证尺寸合理
                    if bw > w * 0.2 and bh > h * 0.2 and bw < w * 0.9 and bh < h * 0.9:
                        axis_boxes.append((x, y, bw, bh))
        
        return axis_boxes

    def _analyze_chart_features(self, roi_gray, roi_edges) -> Dict:
        """分析图表区域的特征"""
        features = {}
        
        try:
            # 边缘密度
            features['edge_density'] = np.mean(roi_edges > 0)
            
            # 计算梯度
            sobelx = cv2.Sobel(roi_gray, cv2.CV_64F, 1, 0, ksize=3)
            sobely = cv2.Sobel(roi_gray, cv2.CV_64F, 0, 1, ksize=3)
            
            # 垂直和水平强度
            features['vertical_strength'] = np.mean((np.abs(sobelx) < 10) & (np.abs(sobely) > 20))
            features['horizontal_strength'] = np.mean((np.abs(sobelx) > 20) & (np.abs(sobely) < 10))
            features['diagonal_strength'] = np.mean((np.abs(sobelx) > 15) & (np.abs(sobely) > 15))
            
            # 检测规律的垂直结构（柱状图特征）
            h, w = roi_gray.shape
            if w > 0:
                vertical_projection = np.sum(roi_edges, axis=0)
                features['has_regular_bars'] = self._check_regular_pattern(vertical_projection)
            
            # 检测连续曲线（折线图特征）
            features['has_continuous_curves'] = self._check_continuous_curves(roi_edges)
            
        except Exception as e:
            logger.debug(f"Feature analysis error: {e}")
            
        return features

    def _classify_chart_type(self, features: Dict) -> Tuple[str, float]:
        """根据特征分类图表类型"""
        # 默认
        chart_type = "line_chart"
        confidence = 0.5
        
        try:
            # 柱状图：强垂直强度 + 规律的竖直结构
            if (features.get('vertical_strength', 0) > 0.15 and 
                features.get('has_regular_bars', False)):
                chart_type = "bar_chart"
                confidence = 0.85
                
            # 折线图：中等边缘密度 + 连续曲线
            elif (features.get('edge_density', 0) > 0.02 and 
                  features.get('has_continuous_curves', False)):
                chart_type = "line_chart"
                confidence = 0.8
                
            # 散点图：高对角线强度 + 低连续性
            elif (features.get('diagonal_strength', 0) > 0.1 and 
                  not features.get('has_continuous_curves', False)):
                chart_type = "scatter_chart"
                confidence = 0.75
                
        except Exception as e:
            logger.debug(f"Chart type classification error: {e}")
            
        return chart_type, confidence

    def _check_regular_pattern(self, projection) -> bool:
        """检查是否有规律的模式（如柱状图的规律分布）"""
        try:
            if len(projection) < 10:
                return False
                
            # 使用FFT检测周期性
            fft = np.fft.fft(projection)
            power = np.abs(fft[:len(fft)//2])
            
            # 排除DC分量
            if len(power) > 1:
                power[0] = 0
                max_power = np.max(power)
                mean_power = np.mean(power)
                
                # 如果有显著的频率峰值，说明有规律性
                return max_power > mean_power * 3
                
        except Exception:
            pass
            
        return False

    def _check_continuous_curves(self, edges) -> bool:
        """检查是否有连续的曲线（折线图特征）"""
        try:
            # 查找轮廓
            contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            
            # 检查是否有长的连续轮廓
            for contour in contours:
                if len(contour) > 50:  # 足够长的轮廓
                    # 计算轮廓的长度与点数比例
                    perimeter = cv2.arcLength(contour, False)
                    if perimeter > edges.shape[1] * 0.3:  # 至少跨越30%的宽度
                        return True
                        
        except Exception:
            pass
            
        return False

    def _calculate_color_diversity(self, hsv_roi) -> float:
        """计算颜色多样性"""
        try:
            if hsv_roi is None or hsv_roi.size == 0 or hsv_roi.shape[0] == 0 or hsv_roi.shape[1] == 0:
                return 0.0

            # 获取色调通道
            hue = hsv_roi[:, :, 0]
            
            # 计算色调的直方图
            hist = cv2.calcHist([hue], [0], None, [12], [0, 180])
            if hist is None:
                return 0.0
            total = float(hist.sum())
            if total <= 0:
                return 0.0
            
            # 归一化
            hist = hist / (total + 1e-6)
            
            # 计算有效颜色数量（占比>5%的颜色）
            effective_colors = np.sum(hist > 0.05)
            
            return float(effective_colors)
            
        except Exception:
            return 0.0

    def _check_pie_sectors(self, hsv_roi) -> bool:
        """检查是否有饼图的扇形分割"""
        try:
            if hsv_roi is None or hsv_roi.size == 0 or hsv_roi.shape[0] == 0 or hsv_roi.shape[1] == 0:
                return False
            
            # 计算色调的标准差（饼图通常有明显的颜色分区）
            hue = hsv_roi[:, :, 0]
            if hue.size == 0:
                return False
            hue_std = float(np.std(hue))
            
            # 计算颜色数量
            hist = cv2.calcHist([hue], [0], None, [12], [0, 180])
            if hist is None:
                return False
            hmax = float(hist.max())
            if hmax <= 0:
                return False
            num_colors = int(np.sum(hist > hmax * 0.1))
            
            # 饼图通常有3-10个明显的颜色区域，色调标准差较高
            return (hue_std > 35.0) and (3 <= num_colors <= 10)
            
        except Exception:
            return False

    def _roi_has_axis_like_lines(self, roi_gray) -> bool:
        """检测 ROI 内是否存在明显的水平/垂直直线结构（轴/网格），用于抑制饼图误报。"""
        try:
            edges = cv2.Canny(roi_gray, 50, 150)
            lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=50, minLineLength=max(10, min(roi_gray.shape[:2])//5), maxLineGap=10)
            if lines is None:
                return False
            # 简单阈值：如果直线较多，认为存在轴样结构
            return len(lines) >= 5
        except Exception:
            return False

    def _merge_and_filter_regions(self, candidates: List[DetectedRegion], img_w: int, img_h: int) -> List[DetectedRegion]:
        """合并重叠区域并过滤低置信度的候选"""
        if not candidates:
            return []
        
        # 按置信度排序
        candidates = sorted(candidates, key=lambda r: r.confidence, reverse=True)
        
        merged = []
        for candidate in candidates:
            # 检查是否与已有区域重叠
            overlapped = False
            for existing in merged:
                if self._calculate_iou(candidate.bbox, existing.bbox) > 0.5:
                    # 类型敏感合并策略：当存在轴类图（bar/line/scatter）与饼图冲突时，优先保留轴类图（只要差距不大）
                    axis_types = {"line_chart", "bar_chart", "scatter_chart"}
                    if (existing.type in axis_types and candidate.type == "pie_chart"):
                        # 只有当 pie 置信度显著更高才替换
                        if candidate.confidence > existing.confidence + 0.12:
                            merged.remove(existing)
                            merged.append(candidate)
                    elif (candidate.type in axis_types and existing.type == "pie_chart"):
                        # 轴类图优先
                        merged.remove(existing)
                        merged.append(candidate)
                    else:
                        # 其他情况使用置信度比较
                        if candidate.confidence > existing.confidence:
                            merged.remove(existing)
                            merged.append(candidate)
                    overlapped = True
                    break
                    
            if not overlapped and candidate.confidence > 0.4:
                merged.append(candidate)
        
        return merged

    def _calculate_iou(self, box1: Tuple[int, int, int, int], box2: Tuple[int, int, int, int]) -> float:
        """计算两个边界框的IoU（交并比）"""
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2
        
        # 计算交集
        xi1 = max(x1, x2)
        yi1 = max(y1, y2)
        xi2 = min(x1 + w1, x2 + w2)
        yi2 = min(y1 + h1, y2 + h2)
        
        inter_area = max(0, xi2 - xi1) * max(0, yi2 - yi1)
        
        # 计算并集
        box1_area = w1 * h1
        box2_area = w2 * h2
        union_area = box1_area + box2_area - inter_area
        
        if union_area == 0:
            return 0.0
            
        return inter_area / union_area

    def _detect_title_regions(self, gray, chart_regions: List[DetectedRegion], w: int, h: int) -> List[DetectedRegion]:
        """检测图表上方的标题区域"""
        title_regions = []
        
        try:
            # 对每个图表区域，检测其上方的文本
            for chart in chart_regions:
                if chart.type in ["line_chart", "bar_chart", "pie_chart", "scatter_chart"]:
                    cx, cy, cw, ch = chart.bbox
                    
                    # 检查上方区域
                    title_y_start = max(0, cy - int(h * 0.15))
                    title_y_end = cy
                    
                    if title_y_end > title_y_start:
                        title_roi = gray[title_y_start:title_y_end, cx:cx+cw]
                        
                        # 使用阈值检测文本区域
                        _, binary = cv2.threshold(title_roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                        
                        # 查找文本轮廓
                        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                        
                        if contours:
                            # 合并所有文本轮廓
                            all_points = np.vstack([c for c in contours])
                            x, y, bw, bh = cv2.boundingRect(all_points)
                            
                            # 调整到原图坐标
                            title_regions.append(DetectedRegion(
                                (cx + x, title_y_start + y, bw, bh),
                                "title",
                                0.6
                            ))
                            
        except Exception as e:
            logger.debug(f"Title detection error: {e}")
            
        return title_regions


_global_detector = ChartDetector()


def get_chart_detector() -> ChartDetector:
    return _global_detector


