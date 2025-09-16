from __future__ import annotations

from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
import random


class VideoAspectRatio(Enum):
    """视频宽高比"""
    PORTRAIT = "9:16"  # 竖屏
    LANDSCAPE = "16:9"  # 横屏


@dataclass
class GridPosition:
    """九宫格位置"""
    row: int  # 0-2
    col: int  # 0-2
    x: int    # 像素 x 坐标
    y: int    # 像素 y 坐标
    width: int   # 区域宽度
    height: int  # 区域高度

    @property
    def position_id(self) -> int:
        """位置ID (1-9)"""
        return self.row * 3 + self.col + 1

    @property
    def is_subtitle_area(self) -> bool:
        """是否为字幕显示区域（第2、3行）"""
        return self.row in [1, 2]

    def contains_point(self, x: int, y: int) -> bool:
        """检查点是否在这个区域内"""
        return (self.x <= x <= self.x + self.width and
                self.y <= y <= self.y + self.height)

    def overlaps_with(self, other: 'GridPosition') -> bool:
        """检查是否与另一个位置重叠"""
        return not (self.x + self.width <= other.x or
                   other.x + other.width <= self.x or
                   self.y + self.height <= other.y or
                   other.y + other.height <= self.y)


@dataclass
class SubtitlePlacement:
    """字幕放置信息"""
    subtitle_index: int
    grid_position: GridPosition
    start_time: float
    end_time: float
    text: str
    conflicts: List[int] = None  # 冲突的字幕索引

    def __post_init__(self):
        if self.conflicts is None:
            self.conflicts = []


class GridLayoutManager:
    """九宫格布局管理器"""

    def __init__(self, video_width: int, video_height: int, aspect_ratio: VideoAspectRatio):
        self.video_width = video_width
        self.video_height = video_height
        self.aspect_ratio = aspect_ratio
        self.grid_positions: List[List[GridPosition]] = []
        self.placements: List[SubtitlePlacement] = []

        self._calculate_grid_positions()

    def _calculate_grid_positions(self):
        """计算九宫格位置"""
        grid_width = self.video_width // 3
        grid_height = self.video_height // 3

        self.grid_positions = []
        for row in range(3):
            row_positions = []
            for col in range(3):
                position = GridPosition(
                    row=row,
                    col=col,
                    x=col * grid_width,
                    y=row * grid_height,
                    width=grid_width,
                    height=grid_height
                )
                row_positions.append(position)
            self.grid_positions.append(row_positions)

    def get_subtitle_positions(self) -> List[GridPosition]:
        """获取可用于字幕显示的位置（第2、3行）"""
        subtitle_positions = []
        for row in [1, 2]:  # 第2、3行
            for col in range(3):
                subtitle_positions.append(self.grid_positions[row][col])
        return subtitle_positions

    def get_position_by_id(self, position_id: int) -> Optional[GridPosition]:
        """根据位置ID获取位置（1-9）"""
        if not 1 <= position_id <= 9:
            return None

        row = (position_id - 1) // 3
        col = (position_id - 1) % 3
        return self.grid_positions[row][col]

    def is_position_available(
        self,
        position: GridPosition,
        start_time: float,
        end_time: float,
        excluded_placements: List[int] = None
    ) -> bool:
        """检查位置在指定时间段是否可用"""
        if excluded_placements is None:
            excluded_placements = []

        for i, placement in enumerate(self.placements):
            if i in excluded_placements:
                continue

            # 检查时间重叠
            if not (end_time <= placement.start_time or start_time >= placement.end_time):
                # 检查位置重叠
                if placement.grid_position.position_id == position.position_id:
                    return False

        return True

    def find_available_position(
        self,
        start_time: float,
        end_time: float,
        preferred_positions: List[int] = None,
        excluded_placements: List[int] = None
    ) -> Optional[GridPosition]:
        """
        寻找可用位置

        Args:
            start_time: 开始时间
            end_time: 结束时间
            preferred_positions: 优先位置列表 (position_id)
            excluded_placements: 排除的放置索引

        Returns:
            可用位置或 None
        """
        subtitle_positions = self.get_subtitle_positions()

        # 如果指定了优先位置，先检查这些位置
        if preferred_positions:
            for pos_id in preferred_positions:
                position = self.get_position_by_id(pos_id)
                if position and position.is_subtitle_area:
                    if self.is_position_available(position, start_time, end_time, excluded_placements):
                        return position

        # 随机顺序检查所有字幕位置
        random_positions = subtitle_positions.copy()
        random.shuffle(random_positions)

        for position in random_positions:
            if self.is_position_available(position, start_time, end_time, excluded_placements):
                return position

        return None

    def add_placement(
        self,
        subtitle_index: int,
        text: str,
        start_time: float,
        end_time: float,
        position: GridPosition
    ) -> SubtitlePlacement:
        """添加字幕放置"""
        placement = SubtitlePlacement(
            subtitle_index=subtitle_index,
            grid_position=position,
            start_time=start_time,
            end_time=end_time,
            text=text
        )

        self.placements.append(placement)
        return placement

    def get_placements_at_time(self, time: float) -> List[SubtitlePlacement]:
        """获取指定时间的所有字幕放置"""
        active_placements = []
        for placement in self.placements:
            if placement.start_time <= time <= placement.end_time:
                active_placements.append(placement)
        return active_placements

    def detect_conflicts(self) -> List[Tuple[int, int]]:
        """检测冲突的字幕放置"""
        conflicts = []

        for i, placement1 in enumerate(self.placements):
            for j, placement2 in enumerate(self.placements[i + 1:], i + 1):
                # 检查时间重叠
                if not (placement1.end_time <= placement2.start_time or
                       placement1.start_time >= placement2.end_time):
                    # 检查位置重叠
                    if placement1.grid_position.position_id == placement2.grid_position.position_id:
                        conflicts.append((i, j))
                        placement1.conflicts.append(j)
                        placement2.conflicts.append(i)

        return conflicts

    def get_layout_stats(self) -> Dict[str, Any]:
        """获取布局统计信息"""
        subtitle_positions = self.get_subtitle_positions()
        position_usage = {pos.position_id: 0 for pos in subtitle_positions}

        # 统计位置使用情况
        for placement in self.placements:
            if placement.grid_position.is_subtitle_area:
                position_usage[placement.grid_position.position_id] += 1

        # 计算时间重叠
        total_conflicts = len(self.detect_conflicts())

        return {
            "total_placements": len(self.placements),
            "position_usage": position_usage,
            "conflict_count": total_conflicts,
            "layout_efficiency": 1 - (total_conflicts / len(self.placements)) if self.placements else 1.0,
            "grid_info": {
                "video_size": (self.video_width, self.video_height),
                "aspect_ratio": self.aspect_ratio.value,
                "grid_cell_size": (self.video_width // 3, self.video_height // 3),
                "subtitle_area_positions": [pos.position_id for pos in subtitle_positions]
            }
        }

    def optimize_layout(self) -> int:
        """
        优化布局，减少冲突

        Returns:
            解决的冲突数量
        """
        conflicts_resolved = 0
        conflicts = self.detect_conflicts()

        for conflict_pair in conflicts:
            i, j = conflict_pair
            placement1 = self.placements[i]
            placement2 = self.placements[j]

            # 尝试为第二个字幕找到新位置
            new_position = self.find_available_position(
                placement2.start_time,
                placement2.end_time,
                excluded_placements=[i]
            )

            if new_position:
                placement2.grid_position = new_position
                conflicts_resolved += 1

        # 重新检测冲突
        self.detect_conflicts()

        return conflicts_resolved

    def clear_placements(self):
        """清空所有放置"""
        self.placements.clear()

    def export_layout_data(self) -> Dict[str, Any]:
        """导出布局数据"""
        return {
            "video_info": {
                "width": self.video_width,
                "height": self.video_height,
                "aspect_ratio": self.aspect_ratio.value
            },
            "grid_positions": [
                [
                    {
                        "position_id": pos.position_id,
                        "row": pos.row,
                        "col": pos.col,
                        "x": pos.x,
                        "y": pos.y,
                        "width": pos.width,
                        "height": pos.height,
                        "is_subtitle_area": pos.is_subtitle_area
                    }
                    for pos in row
                ]
                for row in self.grid_positions
            ],
            "placements": [
                {
                    "subtitle_index": p.subtitle_index,
                    "position_id": p.grid_position.position_id,
                    "start_time": p.start_time,
                    "end_time": p.end_time,
                    "text": p.text,
                    "conflicts": p.conflicts
                }
                for p in self.placements
            ],
            "stats": self.get_layout_stats()
        }


def create_layout_manager(
    video_width: int,
    video_height: int,
    aspect_ratio: str = "auto"
) -> GridLayoutManager:
    """
    创建布局管理器

    Args:
        video_width: 视频宽度
        video_height: 视频高度
        aspect_ratio: 宽高比 ("9:16", "16:9", "auto")

    Returns:
        GridLayoutManager 实例
    """
    if aspect_ratio == "auto":
        if video_width < video_height:
            ratio = VideoAspectRatio.PORTRAIT
        else:
            ratio = VideoAspectRatio.LANDSCAPE
    elif aspect_ratio == "9:16":
        ratio = VideoAspectRatio.PORTRAIT
    elif aspect_ratio == "16:9":
        ratio = VideoAspectRatio.LANDSCAPE
    else:
        raise ValueError(f"Unsupported aspect ratio: {aspect_ratio}")

    return GridLayoutManager(video_width, video_height, ratio)