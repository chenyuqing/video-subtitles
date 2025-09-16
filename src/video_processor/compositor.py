from __future__ import annotations

import os
import tempfile
from typing import List, Dict, Any, Optional, Tuple, Callable
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import logging

# Moviepy导入将在运行时检查
VideoClip = None
CompositeVideoClip = None
ColorClip = None

def _ensure_moviepy():
    """确保moviepy已导入"""
    global VideoClip, CompositeVideoClip, ColorClip
    if VideoClip is None:
        try:
            print("正在导入moviepy...")
            from moviepy.video.VideoClip import VideoClip as VC, ColorClip as CC
            from moviepy.video.compositing.CompositeVideoClip import CompositeVideoClip as CVC
            from moviepy.video.fx import Resize as resize
            VideoClip = VC
            CompositeVideoClip = CVC
            ColorClip = CC
            print("moviepy导入成功")
        except ImportError as e:
            print(f"moviepy导入失败: {e}")
            raise ImportError("moviepy is required for video composition")

from ..subtitle_engine.video_render import VideoSubtitleRenderer
from ..layout.grid_layout import SubtitlePlacement, VideoAspectRatio
from ..srt_parser.mode_processor import ProcessingMode


@dataclass
class VideoConfig:
    """视频配置"""
    width: int
    height: int
    fps: float = 30.0
    duration: float = 10.0
    background_type: str = "transparent"  # "transparent", "green_screen", "custom"
    background_color: Tuple[int, int, int] = (0, 255, 0)
    aspect_ratio: str = "auto"


@dataclass
class RenderConfig:
    """渲染配置"""
    font_name: str = "7px"
    palette: str = "grad-blue"
    direction: str = "vertical"
    reverse_gradient: bool = False
    pixel_width: str = "h"
    style: str = "block"
    color_space: str = "rgb"
    font_size: int = 4


class SubtitleVideoCompositor:
    """字幕视频合成器"""

    def __init__(self, fonts_dir: str):
        self.fonts_dir = fonts_dir
        self.renderer = VideoSubtitleRenderer(fonts_dir)
        self.logger = logging.getLogger(__name__)

    def create_subtitle_video(
        self,
        placements: List[SubtitlePlacement],
        video_config: VideoConfig,
        render_config: RenderConfig,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> str:
        """
        创建字幕视频

        Args:
            placements: 字幕放置列表
            video_config: 视频配置
            render_config: 渲染配置
            progress_callback: 进度回调函数

        Returns:
            输出视频文件路径
        """
        _ensure_moviepy()

        try:
            # 创建基础视频剪辑
            base_clip = self._create_base_clip(video_config)

            # 创建字幕剪辑
            subtitle_clips = self._create_subtitle_clips(
                placements, video_config, render_config, progress_callback
            )

            # 合成最终视频
            if subtitle_clips:
                final_clip = CompositeVideoClip([base_clip] + subtitle_clips)
            else:
                final_clip = base_clip

            # 输出视频
            output_path = self._generate_output_path(video_config, render_config)

            self._write_video(final_clip, output_path, video_config)

            # 清理资源
            final_clip.close()
            base_clip.close()
            for clip in subtitle_clips:
                clip.close()

            return output_path

        except Exception as e:
            self.logger.error(f"Failed to create subtitle video: {str(e)}")
            raise

    def _create_base_clip(self, config: VideoConfig) -> VideoClip:
        """创建基础视频剪辑"""
        if config.background_type == "transparent":
            # 创建透明背景
            clip = ColorClip(
                size=(config.width, config.height),
                color=(0, 0, 0),
                duration=config.duration
            )
            # 设置透明度为0（完全透明）
            mask = ColorClip(size=(config.width, config.height), color=1, is_mask=True, duration=config.duration)
            clip = clip.with_mask(mask)
        elif config.background_type == "green_screen":
            # 创建绿幕背景
            clip = ColorClip(
                size=(config.width, config.height),
                color=(0, 255, 0),
                duration=config.duration
            )
        else:  # custom
            # 创建自定义颜色背景
            clip = ColorClip(
                size=(config.width, config.height),
                color=config.background_color,
                duration=config.duration
            )

        return clip.with_fps(config.fps)

    def _create_subtitle_clips(
        self,
        placements: List[SubtitlePlacement],
        video_config: VideoConfig,
        render_config: RenderConfig,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> List[VideoClip]:
        """创建字幕剪辑列表"""
        clips = []
        total_placements = len(placements)

        for i, placement in enumerate(placements):
            try:
                # 渲染字幕文本为图像
                subtitle_image = self.renderer.render_text_to_image(
                    text=placement.text,
                    font_name=render_config.font_name,
                    palette=render_config.palette,
                    direction=render_config.direction,
                    reverse_gradient=render_config.reverse_gradient,
                    pixel_width=render_config.pixel_width,
                    style=render_config.style,
                    color_space=render_config.color_space,
                    background_type="transparent",  # 字幕层总是使用透明背景
                    font_size=render_config.font_size
                )

                # 创建视频剪辑
                clip = self._image_to_clip(
                    subtitle_image,
                    placement,
                    video_config
                )

                if clip:
                    clips.append(clip)

                # 更新进度
                if progress_callback:
                    progress = (i + 1) / total_placements
                    progress_callback(progress)

            except Exception as e:
                self.logger.warning(f"Failed to create clip for placement {i}: {str(e)}")
                continue

        return clips

    def _image_to_clip(
        self,
        image: Image.Image,
        placement: SubtitlePlacement,
        video_config: VideoConfig
    ) -> Optional[VideoClip]:
        """将图像转换为视频剪辑"""
        try:
            # 转换为numpy数组
            img_array = np.array(image)

            # 创建剪辑函数
            def make_frame(t):
                return img_array

            # 创建视频剪辑
            duration = placement.end_time - placement.start_time
            clip = VideoClip(make_frame, duration=duration)

            # 设置位置和时间
            clip = clip.with_position((
                placement.grid_position.x,
                placement.grid_position.y
            )).with_start(placement.start_time)

            # 设置帧率
            clip = clip.with_fps(video_config.fps)

            return clip

        except Exception as e:
            self.logger.error(f"Failed to convert image to clip: {str(e)}")
            return None

    def _generate_output_path(
        self,
        video_config: VideoConfig,
        render_config: RenderConfig
    ) -> str:
        """生成输出文件路径"""
        timestamp = int(__import__('time').time())
        filename = (
            f"subtitle_{video_config.width}x{video_config.height}_"
            f"{render_config.font_name}_{render_config.palette}_"
            f"{timestamp}.mp4"
        )

        # 使用临时目录
        temp_dir = tempfile.gettempdir()
        return os.path.join(temp_dir, filename)

    def _write_video(
        self,
        clip: VideoClip,
        output_path: str,
        config: VideoConfig
    ):
        """写入视频文件"""
        try:
            # 确保输出目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)

            # 写入视频
            if config.background_type == "transparent":
                print("注意: 透明背景视频编码中。为保证最大兼容性，将使用H.264编码（失去透明度）")
                print("如需透明背景，请专业视频编辑软件处理")
                # 为保证最大兼容性，直接使用H.264编码
                clip.write_videofile(
                    output_path,
                    fps=config.fps,
                    codec='libx264',
                    logger=None
                )
            else:
                clip.write_videofile(
                    output_path,
                    fps=config.fps,
                    codec='libx264',
                    logger=None
                )

        except Exception as e:
            self.logger.error(f"Failed to write video file: {str(e)}")
            raise

    def create_preview_frames(
        self,
        placements: List[SubtitlePlacement],
        video_config: VideoConfig,
        render_config: RenderConfig,
        frame_times: List[float]
    ) -> List[Image.Image]:
        """
        创建预览帧

        Args:
            placements: 字幕放置列表
            video_config: 视频配置
            render_config: 渲染配置
            frame_times: 需要预览的时间点列表

        Returns:
            预览帧图像列表
        """
        preview_frames = []

        for frame_time in frame_times:
            # 创建基础帧
            if video_config.background_type == "transparent":
                frame = Image.new("RGBA", (video_config.width, video_config.height), (0, 0, 0, 0))
            elif video_config.background_type == "green_screen":
                frame = Image.new("RGB", (video_config.width, video_config.height), (0, 255, 0))
            else:
                frame = Image.new("RGB", (video_config.width, video_config.height), video_config.background_color)

            # 添加在这个时间点活跃的字幕
            active_placements = [
                p for p in placements
                if p.start_time <= frame_time <= p.end_time
            ]

            for placement in active_placements:
                try:
                    # 渲染字幕
                    subtitle_image = self.renderer.render_text_to_image(
                        text=placement.text,
                        font_name=render_config.font_name,
                        palette=render_config.palette,
                        direction=render_config.direction,
                        reverse_gradient=render_config.reverse_gradient,
                        pixel_width=render_config.pixel_width,
                        style=render_config.style,
                        color_space=render_config.color_space,
                        background_type="transparent",
                        font_size=render_config.font_size
                    )

                    # 粘贴到帧上
                    frame.paste(
                        subtitle_image,
                        (placement.grid_position.x, placement.grid_position.y),
                        subtitle_image if subtitle_image.mode == 'RGBA' else None
                    )

                except Exception as e:
                    self.logger.warning(f"Failed to render subtitle in preview: {str(e)}")
                    continue

            preview_frames.append(frame)

        return preview_frames

    def get_video_info(self, placements: List[SubtitlePlacement]) -> Dict[str, Any]:
        """获取视频信息"""
        if not placements:
            return {
                "duration": 0,
                "subtitle_count": 0,
                "time_range": (0, 0),
                "active_positions": []
            }

        start_time = min(p.start_time for p in placements)
        end_time = max(p.end_time for p in placements)
        duration = end_time - start_time

        # 统计使用的位置
        used_positions = set(p.grid_position.position_id for p in placements)

        return {
            "duration": duration,
            "subtitle_count": len(placements),
            "time_range": (start_time, end_time),
            "active_positions": sorted(list(used_positions)),
            "max_concurrent": self._calculate_max_concurrent(placements)
        }

    def _calculate_max_concurrent(self, placements: List[SubtitlePlacement]) -> int:
        """计算最大并发字幕数"""
        if not placements:
            return 0

        # 创建时间点事件列表
        events = []
        for placement in placements:
            events.append((placement.start_time, 1))  # 开始事件
            events.append((placement.end_time, -1))   # 结束事件

        events.sort()

        max_concurrent = 0
        current_concurrent = 0

        for time, delta in events:
            current_concurrent += delta
            max_concurrent = max(max_concurrent, current_concurrent)

        return max_concurrent


def create_video_config(
    width: int,
    height: int,
    duration: float,
    background_type: str = "transparent",
    fps: float = 30.0
) -> VideoConfig:
    """创建视频配置的便捷函数"""
    return VideoConfig(
        width=width,
        height=height,
        fps=fps,
        duration=duration,
        background_type=background_type
    )


def create_render_config(
    font_name: str = "7px",
    palette: str = "grad-blue",
    style: str = "block",
    font_size: int = 4
) -> RenderConfig:
    """创建渲染配置的便捷函数"""
    return RenderConfig(
        font_name=font_name,
        palette=palette,
        style=style,
        font_size=font_size
    )