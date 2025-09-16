from __future__ import annotations

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import copy

from .parser import SubtitleItem, SRTParser
from ..layout.grid_layout import GridLayoutManager, SubtitlePlacement


class ProcessingMode(Enum):
    """字幕处理模式"""
    SMART = "smart"           # 智能位置模式
    STRICT = "strict"         # 严格无重叠模式
    FAST = "fast"             # 快节奏模式
    COMPACT = "compact"       # 压缩优化模式
    QUEUE = "queue"           # 队列模式


@dataclass
class ModeConfig:
    """模式配置"""
    min_gap: float = 0.2      # 最小间隔（秒）
    max_concurrent: int = 6   # 最大同时显示数量
    allow_overlap: bool = True # 是否允许时间重叠
    auto_adjust_timing: bool = False  # 是否自动调整时间
    preserve_duration: bool = True    # 是否保持原始时长


class ModeProcessor:
    """模式处理器"""

    def __init__(self, layout_manager: GridLayoutManager):
        self.layout_manager = layout_manager
        self.mode_configs = self._init_mode_configs()

    def _init_mode_configs(self) -> Dict[ProcessingMode, ModeConfig]:
        """初始化模式配置"""
        return {
            ProcessingMode.SMART: ModeConfig(
                min_gap=0.1,
                max_concurrent=6,
                allow_overlap=True,
                auto_adjust_timing=True,
                preserve_duration=True
            ),
            ProcessingMode.STRICT: ModeConfig(
                min_gap=0.2,
                max_concurrent=1,
                allow_overlap=False,
                auto_adjust_timing=True,
                preserve_duration=False
            ),
            ProcessingMode.FAST: ModeConfig(
                min_gap=0.0,
                max_concurrent=6,
                allow_overlap=True,
                auto_adjust_timing=False,
                preserve_duration=True
            ),
            ProcessingMode.COMPACT: ModeConfig(
                min_gap=0.1,
                max_concurrent=4,
                allow_overlap=True,
                auto_adjust_timing=True,
                preserve_duration=False
            ),
            ProcessingMode.QUEUE: ModeConfig(
                min_gap=0.3,
                max_concurrent=1,
                allow_overlap=False,
                auto_adjust_timing=True,
                preserve_duration=True
            )
        }

    def process_subtitles(
        self,
        subtitles: List[SubtitleItem],
        mode: ProcessingMode,
        custom_config: Optional[ModeConfig] = None
    ) -> List[SubtitlePlacement]:
        """
        根据指定模式处理字幕

        Args:
            subtitles: 字幕列表
            mode: 处理模式
            custom_config: 自定义配置

        Returns:
            字幕放置列表
        """
        config = custom_config or self.mode_configs[mode]
        self.layout_manager.clear_placements()

        if mode == ProcessingMode.SMART:
            return self._process_smart_mode(subtitles, config)
        elif mode == ProcessingMode.STRICT:
            return self._process_strict_mode(subtitles, config)
        elif mode == ProcessingMode.FAST:
            return self._process_fast_mode(subtitles, config)
        elif mode == ProcessingMode.COMPACT:
            return self._process_compact_mode(subtitles, config)
        elif mode == ProcessingMode.QUEUE:
            return self._process_queue_mode(subtitles, config)
        else:
            raise ValueError(f"Unsupported mode: {mode}")

    def _process_smart_mode(
        self,
        subtitles: List[SubtitleItem],
        config: ModeConfig
    ) -> List[SubtitlePlacement]:
        """智能位置模式：优先使用不同位置，位置不够时调整时间"""
        placements = []

        for subtitle in subtitles:
            start_time = subtitle.start_time.total_seconds()
            end_time = subtitle.end_time.total_seconds()

            # 寻找可用位置
            position = self.layout_manager.find_available_position(
                start_time, end_time
            )

            if position:
                # 直接放置
                placement = self.layout_manager.add_placement(
                    subtitle.index,
                    subtitle.text,
                    start_time,
                    end_time,
                    position
                )
                placements.append(placement)
            else:
                # 尝试轻微调整时间
                adjusted_start = self._find_next_available_time(start_time, config.min_gap)
                adjusted_end = adjusted_start + subtitle.duration

                position = self.layout_manager.find_available_position(
                    adjusted_start, adjusted_end
                )

                if position:
                    placement = self.layout_manager.add_placement(
                        subtitle.index,
                        subtitle.text,
                        adjusted_start,
                        adjusted_end,
                        position
                    )
                    placements.append(placement)

        return placements

    def _process_strict_mode(
        self,
        subtitles: List[SubtitleItem],
        config: ModeConfig
    ) -> List[SubtitlePlacement]:
        """严格无重叠模式：绝对不允许时间重叠"""
        placements = []
        last_end_time = 0.0

        for subtitle in subtitles:
            original_start = subtitle.start_time.total_seconds()
            original_end = subtitle.end_time.total_seconds()

            # 确保不与之前的字幕重叠
            adjusted_start = max(original_start, last_end_time + config.min_gap)
            adjusted_end = adjusted_start + subtitle.duration

            # 寻找可用位置（通常是第一个可用位置）
            subtitle_positions = self.layout_manager.get_subtitle_positions()
            position = subtitle_positions[0]  # 严格模式通常使用固定位置

            placement = self.layout_manager.add_placement(
                subtitle.index,
                subtitle.text,
                adjusted_start,
                adjusted_end,
                position
            )
            placements.append(placement)

            last_end_time = adjusted_end

        return placements

    def _process_fast_mode(
        self,
        subtitles: List[SubtitleItem],
        config: ModeConfig
    ) -> List[SubtitlePlacement]:
        """快节奏模式：保持原始时间，允许大量重叠"""
        placements = []

        for subtitle in subtitles:
            start_time = subtitle.start_time.total_seconds()
            end_time = subtitle.end_time.total_seconds()

            # 尝试找到可用位置，找不到就随机分配
            position = self.layout_manager.find_available_position(start_time, end_time)

            if not position:
                # 随机选择一个字幕区域位置
                subtitle_positions = self.layout_manager.get_subtitle_positions()
                import random
                position = random.choice(subtitle_positions)

            placement = self.layout_manager.add_placement(
                subtitle.index,
                subtitle.text,
                start_time,
                end_time,
                position
            )
            placements.append(placement)

        return placements

    def _process_compact_mode(
        self,
        subtitles: List[SubtitleItem],
        config: ModeConfig
    ) -> List[SubtitlePlacement]:
        """压缩优化模式：智能压缩显示时间"""
        placements = []

        # 计算字符阅读时间（基于阅读速度）
        reading_speed = 3.0  # 字符/秒

        for subtitle in subtitles:
            start_time = subtitle.start_time.total_seconds()

            # 计算最小阅读时间
            min_duration = len(subtitle.text) / reading_speed
            min_duration = max(min_duration, 1.0)  # 最少1秒

            # 使用压缩后的时长
            compressed_end = start_time + min_duration

            position = self.layout_manager.find_available_position(
                start_time, compressed_end
            )

            if not position:
                # 尝试延后开始时间
                adjusted_start = self._find_next_available_time(start_time, config.min_gap)
                compressed_end = adjusted_start + min_duration
                position = self.layout_manager.find_available_position(
                    adjusted_start, compressed_end
                )

            if position:
                placement = self.layout_manager.add_placement(
                    subtitle.index,
                    subtitle.text,
                    start_time if position else adjusted_start,
                    compressed_end,
                    position
                )
                placements.append(placement)

        return placements

    def _process_queue_mode(
        self,
        subtitles: List[SubtitleItem],
        config: ModeConfig
    ) -> List[SubtitlePlacement]:
        """队列模式：依次显示，保持完整时长"""
        placements = []
        queue_end_time = 0.0

        # 使用固定位置（中央位置）
        subtitle_positions = self.layout_manager.get_subtitle_positions()
        center_position = subtitle_positions[1]  # 选择中央位置

        for subtitle in subtitles:
            original_start = subtitle.start_time.total_seconds()

            # 在队列中安排时间
            queue_start = max(original_start, queue_end_time + config.min_gap)
            queue_end = queue_start + subtitle.duration

            placement = self.layout_manager.add_placement(
                subtitle.index,
                subtitle.text,
                queue_start,
                queue_end,
                center_position
            )
            placements.append(placement)

            queue_end_time = queue_end

        return placements

    def _find_next_available_time(self, preferred_time: float, min_gap: float) -> float:
        """寻找下一个可用时间"""
        # 检查所有现有放置，找到最早的可用时间
        occupied_times = []
        for placement in self.layout_manager.placements:
            occupied_times.append((placement.start_time, placement.end_time))

        occupied_times.sort()

        current_time = preferred_time
        for start, end in occupied_times:
            if current_time < end + min_gap:
                current_time = end + min_gap

        return current_time

    def analyze_mode_performance(
        self,
        subtitles: List[SubtitleItem],
        placements: List[SubtitlePlacement]
    ) -> Dict[str, Any]:
        """分析模式处理性能"""
        if not subtitles or not placements:
            return {}

        # 计算时间偏移
        time_shifts = []
        for i, placement in enumerate(placements):
            if i < len(subtitles):
                original_start = subtitles[i].start_time.total_seconds()
                shift = abs(placement.start_time - original_start)
                time_shifts.append(shift)

        # 计算位置分布
        position_usage = {}
        for placement in placements:
            pos_id = placement.grid_position.position_id
            position_usage[pos_id] = position_usage.get(pos_id, 0) + 1

        # 检测冲突
        conflicts = self.layout_manager.detect_conflicts()

        return {
            "processed_count": len(placements),
            "success_rate": len(placements) / len(subtitles),
            "avg_time_shift": sum(time_shifts) / len(time_shifts) if time_shifts else 0,
            "max_time_shift": max(time_shifts) if time_shifts else 0,
            "conflict_count": len(conflicts),
            "position_distribution": position_usage,
            "layout_efficiency": self.layout_manager.get_layout_stats()["layout_efficiency"]
        }

    def get_mode_recommendations(
        self,
        analysis: Any  # SRTAnalysis
    ) -> Dict[ProcessingMode, Dict[str, Any]]:
        """获取模式推荐"""
        recommendations = {}

        for mode in ProcessingMode:
            config = self.mode_configs[mode]

            # 基于分析结果评估适合度
            suitability_score = self._calculate_mode_suitability(mode, analysis)

            recommendations[mode] = {
                "suitability_score": suitability_score,
                "pros": self._get_mode_pros(mode),
                "cons": self._get_mode_cons(mode),
                "best_for": self._get_mode_best_use_cases(mode),
                "config": {
                    "min_gap": config.min_gap,
                    "max_concurrent": config.max_concurrent,
                    "allow_overlap": config.allow_overlap,
                    "auto_adjust_timing": config.auto_adjust_timing
                }
            }

        return recommendations

    def _calculate_mode_suitability(self, mode: ProcessingMode, analysis: Any) -> float:
        """计算模式适合度评分 (0-1)"""
        if not analysis:
            return 0.5

        overlap_ratio = analysis.overlap_count / analysis.total_subtitles if analysis.total_subtitles > 0 else 0

        if mode == ProcessingMode.SMART:
            # 智能模式适合中等重叠情况
            if overlap_ratio < 0.2:
                return 0.9
            elif overlap_ratio < 0.4:
                return 0.8
            else:
                return 0.6

        elif mode == ProcessingMode.STRICT:
            # 严格模式适合无重叠或重叠很少的情况
            return 1.0 - overlap_ratio

        elif mode == ProcessingMode.FAST:
            # 快节奏模式适合高语速情况
            speed_factor = min(analysis.chars_per_minute / 300, 1.0)
            return speed_factor

        elif mode == ProcessingMode.COMPACT:
            # 压缩模式适合短时长字幕
            duration_factor = max(0, 1.0 - analysis.avg_subtitle_duration / 3.0)
            return duration_factor

        elif mode == ProcessingMode.QUEUE:
            # 队列模式适合高重叠情况
            return overlap_ratio

        return 0.5

    def _get_mode_pros(self, mode: ProcessingMode) -> List[str]:
        """获取模式优点"""
        pros_map = {
            ProcessingMode.SMART: ["平衡同步性和可读性", "智能位置分配", "适合大多数场景"],
            ProcessingMode.STRICT: ["确保完整阅读", "无时间重叠", "信息不丢失"],
            ProcessingMode.FAST: ["保持时间同步", "适合快节奏内容", "最大信息密度"],
            ProcessingMode.COMPACT: ["优化显示时间", "提高空间利用率", "适合密集对话"],
            ProcessingMode.QUEUE: ["信息完整显示", "避免视觉冲突", "适合教学内容"]
        }
        return pros_map.get(mode, [])

    def _get_mode_cons(self, mode: ProcessingMode) -> List[str]:
        """获取模式缺点"""
        cons_map = {
            ProcessingMode.SMART: ["可能轻微延迟", "复杂场景效果一般"],
            ProcessingMode.STRICT: ["可能严重延迟", "时间不同步"],
            ProcessingMode.FAST: ["可能信息过载", "阅读压力大"],
            ProcessingMode.COMPACT: ["可能阅读时间不够", "信息可能丢失"],
            ProcessingMode.QUEUE: ["严重延迟", "失去时间同步性"]
        }
        return cons_map.get(mode, [])

    def _get_mode_best_use_cases(self, mode: ProcessingMode) -> List[str]:
        """获取模式最佳使用场景"""
        use_cases_map = {
            ProcessingMode.SMART: ["一般视频字幕", "娱乐内容", "社交媒体视频"],
            ProcessingMode.STRICT: ["正式演讲", "新闻播报", "重要信息传达"],
            ProcessingMode.FAST: ["快节奏视频", "音乐视频", "游戏解说"],
            ProcessingMode.COMPACT: ["密集对话", "访谈节目", "辩论视频"],
            ProcessingMode.QUEUE: ["教学视频", "技术讲解", "详细说明"]
        }
        return use_cases_map.get(mode, [])