from __future__ import annotations

import pysrt
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
from datetime import timedelta
import re


@dataclass
class SubtitleItem:
    """字幕项数据结构"""
    index: int
    start_time: timedelta
    end_time: timedelta
    text: str

    @property
    def duration(self) -> float:
        """持续时间（秒）"""
        return (self.end_time - self.start_time).total_seconds()

    def overlaps_with(self, other: 'SubtitleItem') -> bool:
        """检查是否与另一个字幕项在时间上重叠"""
        return not (self.end_time <= other.start_time or self.start_time >= other.end_time)

    def overlap_duration(self, other: 'SubtitleItem') -> float:
        """计算与另一个字幕项的重叠时长（秒）"""
        if not self.overlaps_with(other):
            return 0.0

        overlap_start = max(self.start_time, other.start_time)
        overlap_end = min(self.end_time, other.end_time)
        return (overlap_end - overlap_start).total_seconds()


@dataclass
class SRTAnalysis:
    """SRT 文件分析结果"""
    total_subtitles: int
    total_duration: float
    overlap_count: int
    overlap_pairs: List[Tuple[int, int]]  # 重叠的字幕索引对
    avg_subtitle_duration: float
    chars_per_minute: float
    densest_period: Optional[Tuple[float, float, int]]  # (开始时间, 结束时间, 字幕数量)
    recommended_mode: str


class SRTParser:
    """SRT 文件解析器"""

    def __init__(self):
        self.subtitles: List[SubtitleItem] = []
        self.analysis: Optional[SRTAnalysis] = None

    def parse_file(self, file_path: str, encoding: str = 'utf-8') -> List[SubtitleItem]:
        """
        解析 SRT 文件

        Args:
            file_path: SRT 文件路径
            encoding: 文件编码

        Returns:
            字幕项列表
        """
        try:
            subs = pysrt.open(file_path, encoding=encoding)
            self.subtitles = []

            for sub in subs:
                subtitle_item = SubtitleItem(
                    index=sub.index,
                    start_time=self._to_timedelta(sub.start),
                    end_time=self._to_timedelta(sub.end),
                    text=self._clean_text(sub.text)
                )
                self.subtitles.append(subtitle_item)

            return self.subtitles

        except Exception as e:
            raise ValueError(f"Failed to parse SRT file: {str(e)}")

    def parse_content(self, content: str) -> List[SubtitleItem]:
        """
        解析 SRT 内容字符串

        Args:
            content: SRT 内容

        Returns:
            字幕项列表
        """
        try:
            subs = pysrt.SubRipFile.from_string(content)
            self.subtitles = []

            for sub in subs:
                subtitle_item = SubtitleItem(
                    index=sub.index,
                    start_time=self._to_timedelta(sub.start),
                    end_time=self._to_timedelta(sub.end),
                    text=self._clean_text(sub.text)
                )
                self.subtitles.append(subtitle_item)

            return self.subtitles

        except Exception as e:
            raise ValueError(f"Failed to parse SRT content: {str(e)}")

    def analyze(self) -> SRTAnalysis:
        """
        分析 SRT 文件特征

        Returns:
            分析结果
        """
        if not self.subtitles:
            raise ValueError("No subtitles to analyze. Parse a file first.")

        # 基本统计
        total_subtitles = len(self.subtitles)
        total_duration = (self.subtitles[-1].end_time - self.subtitles[0].start_time).total_seconds()

        # 计算平均字幕时长
        avg_duration = sum(sub.duration for sub in self.subtitles) / total_subtitles

        # 计算字符/分钟速度
        total_chars = sum(len(sub.text) for sub in self.subtitles)
        chars_per_minute = (total_chars / total_duration) * 60 if total_duration > 0 else 0

        # 检测重叠
        overlap_pairs = self._find_overlaps()
        overlap_count = len(overlap_pairs)

        # 找到最密集的时间段
        densest_period = self._find_densest_period()

        # 推荐模式
        recommended_mode = self._recommend_mode(
            overlap_count,
            total_subtitles,
            chars_per_minute,
            avg_duration
        )

        self.analysis = SRTAnalysis(
            total_subtitles=total_subtitles,
            total_duration=total_duration,
            overlap_count=overlap_count,
            overlap_pairs=overlap_pairs,
            avg_subtitle_duration=avg_duration,
            chars_per_minute=chars_per_minute,
            densest_period=densest_period,
            recommended_mode=recommended_mode
        )

        return self.analysis

    def _to_timedelta(self, pysrt_time) -> timedelta:
        """将 pysrt 时间对象转换为 timedelta"""
        return timedelta(
            hours=pysrt_time.hours,
            minutes=pysrt_time.minutes,
            seconds=pysrt_time.seconds,
            milliseconds=pysrt_time.milliseconds
        )

    def _clean_text(self, text: str) -> str:
        """清理字幕文本"""
        # 移除 HTML 标签
        text = re.sub(r'<[^>]+>', '', text)
        # 移除多余的空白
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def _find_overlaps(self) -> List[Tuple[int, int]]:
        """找到所有重叠的字幕对"""
        overlaps = []

        for i in range(len(self.subtitles)):
            for j in range(i + 1, len(self.subtitles)):
                if self.subtitles[i].overlaps_with(self.subtitles[j]):
                    overlaps.append((i, j))

        return overlaps

    def _find_densest_period(self, window_seconds: float = 60.0) -> Optional[Tuple[float, float, int]]:
        """找到最密集的时间段"""
        if not self.subtitles:
            return None

        max_density = 0
        densest_start = 0
        densest_end = window_seconds

        # 滑动窗口查找最密集区间
        start_time = self.subtitles[0].start_time.total_seconds()
        end_time = self.subtitles[-1].end_time.total_seconds()

        for window_start in range(int(start_time), int(end_time), 10):  # 每10秒移动一次窗口
            window_end = window_start + window_seconds

            # 计算这个窗口内的字幕数量
            count = sum(
                1 for sub in self.subtitles
                if (sub.start_time.total_seconds() < window_end and
                    sub.end_time.total_seconds() > window_start)
            )

            if count > max_density:
                max_density = count
                densest_start = window_start
                densest_end = window_end

        return (densest_start, densest_end, max_density) if max_density > 0 else None

    def _recommend_mode(
        self,
        overlap_count: int,
        total_subtitles: int,
        chars_per_minute: float,
        avg_duration: float
    ) -> str:
        """基于分析结果推荐显示模式"""

        overlap_ratio = overlap_count / total_subtitles if total_subtitles > 0 else 0

        # 如果没有重叠，推荐严格模式
        if overlap_ratio == 0:
            return "strict"

        # 如果重叠很少且语速不快，推荐智能模式
        if overlap_ratio < 0.1 and chars_per_minute < 200:
            return "smart"

        # 如果语速很快，推荐快节奏模式
        if chars_per_minute > 300:
            return "fast"

        # 如果平均时长很短，推荐压缩模式
        if avg_duration < 1.5:
            return "compact"

        # 如果重叠很多，推荐队列模式
        if overlap_ratio > 0.3:
            return "queue"

        # 默认推荐智能模式
        return "smart"

    def get_subtitle_at_time(self, time_seconds: float) -> List[SubtitleItem]:
        """获取指定时间点的所有字幕"""
        active_subtitles = []

        for subtitle in self.subtitles:
            start_sec = subtitle.start_time.total_seconds()
            end_sec = subtitle.end_time.total_seconds()

            if start_sec <= time_seconds <= end_sec:
                active_subtitles.append(subtitle)

        return active_subtitles

    def export_analysis_report(self) -> Dict[str, Any]:
        """导出分析报告"""
        if not self.analysis:
            raise ValueError("No analysis available. Run analyze() first.")

        report = {
            "basic_stats": {
                "total_subtitles": self.analysis.total_subtitles,
                "total_duration_minutes": round(self.analysis.total_duration / 60, 2),
                "avg_subtitle_duration": round(self.analysis.avg_subtitle_duration, 2),
                "chars_per_minute": round(self.analysis.chars_per_minute, 1)
            },
            "overlap_analysis": {
                "overlap_count": self.analysis.overlap_count,
                "overlap_ratio": round(self.analysis.overlap_count / self.analysis.total_subtitles, 3),
                "overlap_pairs": self.analysis.overlap_pairs[:10]  # 只显示前10个重叠对
            },
            "density_analysis": {
                "densest_period": self.analysis.densest_period
            },
            "recommendation": {
                "recommended_mode": self.analysis.recommended_mode,
                "mode_explanation": self._get_mode_explanation(self.analysis.recommended_mode)
            }
        }

        return report

    def _get_mode_explanation(self, mode: str) -> str:
        """获取模式说明"""
        explanations = {
            "smart": "智能位置模式 - 平衡同步性和可读性，适合大多数场景",
            "strict": "严格无重叠模式 - 确保完整阅读，可能延迟显示",
            "fast": "快节奏模式 - 保持时间同步，适合快语速内容",
            "compact": "压缩优化模式 - 智能调整显示时间，适合密集对话",
            "queue": "队列模式 - 依次显示，可能严重延迟但信息完整"
        }
        return explanations.get(mode, "未知模式")