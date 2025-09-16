from __future__ import annotations

import io
from typing import List, Tuple, Optional, Dict, Any
from PIL import Image, ImageDraw
import numpy as np

from .fonts_loader import FontRegistry, rasterize_text_to_grid
from .render import wrap_and_render
from .palettes import PALETTES, DEFAULT_PALETTE_NAME


class VideoSubtitleRenderer:
    """视频字幕渲染器，扩展原有渲染引擎支持视频场景"""

    def __init__(self, fonts_dir: str):
        self.registry = FontRegistry.from_fonts_dir(fonts_dir)
        self.registry.load_from_json()

    def render_text_to_image(
        self,
        text: str,
        font_name: str = "7px",
        palette: str = DEFAULT_PALETTE_NAME,
        direction: str = "vertical",
        reverse_gradient: bool = False,
        pixel_width: str = "h",
        style: str = "block",
        color_space: str = "rgb",
        background_type: str = "transparent",
        background_color: Tuple[int, int, int] = (0, 255, 0),
        target_width: Optional[int] = None,
        target_height: Optional[int] = None,
        font_size: int = 4
    ) -> Image.Image:
        """
        将文本渲染为 PIL Image 对象

        Args:
            text: 要渲染的文本
            font_name: 字体名称
            palette: 色板名称
            direction: 渐变方向
            reverse_gradient: 是否反转渐变
            pixel_width: 像素宽度模式 (h/f/hf)
            style: 样式 (block/shade/simpleBlock/none)
            color_space: 色彩空间 (rgb/oklab)
            background_type: 背景类型 ("transparent", "green_screen", "custom")
            background_color: 自定义背景色 (RGB)
            target_width: 目标宽度 (像素)
            target_height: 目标高度 (像素)

        Returns:
            PIL Image 对象
        """
        try:
            spec = self.registry.get(font_name)
        except Exception as e:
            raise ValueError(f"Font error: {e}")

        try:
            grid, meta = rasterize_text_to_grid(text, spec, self.registry.fonts_dir, 1)
        except Exception as e:
            raise ValueError(f"Render error: {e}")

        # 直接从像素网格渲染图像，而不是通过ASCII转换
        return self._grid_to_image(
            grid,
            meta,
            palette,
            direction,
            reverse_gradient,
            pixel_width,
            style,
            color_space,
            background_type,
            background_color,
            target_width,
            target_height,
            font_size
        )

    def _grid_to_image(
        self,
        grid: List[List[bool]],
        meta: Dict,
        palette: str,
        direction: str,
        reverse_gradient: bool,
        pixel_width: str,
        style: str,
        color_space: str,
        background_type: str,
        background_color: Tuple[int, int, int],
        target_width: Optional[int] = None,
        target_height: Optional[int] = None,
        font_size: int = 4
    ) -> Image.Image:
        """直接从像素网格生成图像"""

        if not grid or not grid[0]:
            return Image.new("RGBA", (100, 50), (0, 0, 0, 0))

        # 获取网格尺寸
        grid_height = len(grid)
        grid_width = len(grid[0])

        # 计算像素大小 - 将字体放大5倍实现35px/45px效果
        base_pixel_size = font_size * 5  # 基础放大5倍
        pixel_size = base_pixel_size

        if target_width and target_height:
            # 如果指定了目标尺寸，计算合适的像素大小
            calculated_size = min(target_width // grid_width, target_height // grid_height)
            pixel_size = max(calculated_size, base_pixel_size)  # 至少使用5倍放大后的大小

        # 计算图像尺寸
        image_width = grid_width * pixel_size
        image_height = grid_height * pixel_size

        # 创建图像
        if background_type == "transparent":
            image = Image.new("RGBA", (image_width, image_height), (0, 0, 0, 0))
        else:
            if background_type == "green_screen":
                bg_color = (0, 255, 0, 255)
            else:  # custom
                bg_color = (*background_color, 255)
            image = Image.new("RGBA", (image_width, image_height), bg_color)

        # 获取颜色渐变
        from .palettes import PALETTES
        if palette in PALETTES:
            colors = PALETTES[palette]
        else:
            colors = ["#ffffff"]  # 默认白色

        # 根据渐变方向生成颜色映射
        color_map = self._generate_color_map(grid_height, grid_width, colors, direction, reverse_gradient)

        # 绘制像素
        pixels = image.load()
        for y in range(grid_height):
            for x in range(grid_width):
                if grid[y][x]:  # 如果该像素应该被填充
                    color = color_map[y][x]
                    # 将颜色绘制到对应的像素区域
                    for py in range(y * pixel_size, (y + 1) * pixel_size):
                        for px in range(x * pixel_size, (x + 1) * pixel_size):
                            if px < image_width and py < image_height:
                                pixels[px, py] = color

        return image

    def _generate_color_map(self, height: int, width: int, colors: List[str], direction: str, reverse: bool):
        """生成颜色映射"""
        color_map = [[None for _ in range(width)] for _ in range(height)]

        # 解析颜色
        def hex_to_rgb(hex_color):
            hex_color = hex_color.lstrip('#')
            return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

        rgb_colors = [hex_to_rgb(c) for c in colors]

        if len(rgb_colors) == 1:
            # 单色
            base_color = rgb_colors[0]
            for y in range(height):
                for x in range(width):
                    color_map[y][x] = (*base_color, 255)
        else:
            # 渐变色
            for y in range(height):
                for x in range(width):
                    if direction == "vertical":
                        progress = y / max(height - 1, 1)
                    elif direction == "horizontal":
                        progress = x / max(width - 1, 1)
                    else:  # diagonal
                        progress = (x + y) / max(width + height - 2, 1)

                    if reverse:
                        progress = 1.0 - progress

                    # 在颜色之间插值
                    color_index = progress * (len(rgb_colors) - 1)
                    index1 = int(color_index)
                    index2 = min(index1 + 1, len(rgb_colors) - 1)
                    factor = color_index - index1

                    color1 = rgb_colors[index1]
                    color2 = rgb_colors[index2]

                    # 线性插值
                    r = int(color1[0] + (color2[0] - color1[0]) * factor)
                    g = int(color1[1] + (color2[1] - color1[1]) * factor)
                    b = int(color1[2] + (color2[2] - color1[2]) * factor)

                    color_map[y][x] = (r, g, b, 255)

        return color_map

    def _ascii_to_image(
        self,
        ascii_text: str,
        background_type: str,
        background_color: Tuple[int, int, int],
        target_width: Optional[int],
        target_height: Optional[int]
    ) -> Image.Image:
        """将带 ANSI 颜色码的 ASCII 文本转换为图像"""

        lines = ascii_text.strip().split('\n')
        if not lines:
            return Image.new("RGBA", (100, 50), (0, 0, 0, 0))

        # 估算字符尺寸 (monospace) - 根据目标分辨率调整大小
        # 显著增加字符大小以确保字幕清晰可见
        if target_width and target_width >= 1080:
            char_width = 48  # 像素 - 6倍大小，超大字符
            char_height = 96  # 像素 - 6倍大小，超大字符
        elif target_width and target_width >= 720:
            char_width = 32  # 像素 - 4倍大小，大字符
            char_height = 64  # 像素 - 4倍大小，大字符
        else:
            char_width = 24  # 像素 - 3倍大小，中等字符
            char_height = 48  # 像素 - 3倍大小，中等字符

        # 计算图像尺寸
        max_line_length = max(len(self._strip_ansi(line)) for line in lines)
        image_width = max_line_length * char_width
        image_height = len(lines) * char_height

        # 如果指定了目标尺寸，使用目标尺寸
        if target_width and target_height:
            image_width = target_width
            image_height = target_height
            # 重新计算字符尺寸
            char_width = target_width // max_line_length if max_line_length > 0 else char_width
            char_height = target_height // len(lines) if len(lines) > 0 else char_height

        # 创建图像
        if background_type == "transparent":
            image = Image.new("RGBA", (image_width, image_height), (0, 0, 0, 0))
        else:
            if background_type == "green_screen":
                bg_color = (0, 255, 0, 255)
            else:  # custom
                bg_color = (*background_color, 255)
            image = Image.new("RGBA", (image_width, image_height), bg_color)

        draw = ImageDraw.Draw(image)

        # 渲染每一行
        y = 0
        for line in lines:
            self._render_line_to_image(draw, line, 0, y, char_width, char_height)
            y += char_height

        return image

    def _strip_ansi(self, text: str) -> str:
        """移除 ANSI 转义序列"""
        import re
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def _render_line_to_image(
        self,
        draw: ImageDraw.ImageDraw,
        line: str,
        x: int,
        y: int,
        char_width: int,
        char_height: int
    ):
        """将一行文本渲染到图像上，处理 ANSI 颜色"""

        # 简化实现：先移除 ANSI 码，用白色渲染
        # 在实际实现中，应该解析 ANSI 颜色码并应用相应颜色
        clean_text = self._strip_ansi(line)

        try:
            # 尝试使用合适大小的字体
            from PIL import ImageFont
            # 根据字符高度计算合适的字体大小
            font_size = min(char_height - 4, char_width - 2)  # 稍小于字符尺寸
            font_size = max(font_size, 12)  # 最小12像素

            try:
                # 尝试使用系统等宽字体
                font = ImageFont.truetype("/System/Library/Fonts/Monaco.ttc", font_size)
            except:
                try:
                    font = ImageFont.truetype("/System/Library/Fonts/Courier New.ttc", font_size)
                except:
                    font = ImageFont.load_default()

            draw.text((x, y), clean_text, fill=(255, 255, 255, 255), font=font)
        except Exception:
            # 如果字体渲染失败，绘制矩形块代替
            for i, char in enumerate(clean_text):
                if char != ' ':
                    char_x = x + i * char_width
                    char_y = y
                    draw.rectangle(
                        [char_x, char_y, char_x + char_width, char_y + char_height],
                        fill=(255, 255, 255, 255)
                    )

    def get_text_dimensions(
        self,
        text: str,
        font_name: str = "7px",
        pixel_width: str = "h"
    ) -> Tuple[int, int]:
        """
        获取渲染后的文本尺寸

        Returns:
            (width, height) 像素尺寸
        """
        try:
            spec = self.registry.get(font_name)
            grid, meta = rasterize_text_to_grid(text, spec, self.registry.fonts_dir, 1)

            # 基于网格计算尺寸
            height = len(grid)
            width = len(grid[0]) if height > 0 else 0

            # 根据像素宽度模式调整 - 使用5倍放大的基准尺寸
            if pixel_width == "f":  # 全角
                char_pixel_width = 80   # 原16像素 * 5倍
            elif pixel_width == "hf":  # 半全角
                char_pixel_width = 80   # 原16像素 * 5倍
            else:  # "h" 半角
                char_pixel_width = 40   # 原8像素 * 5倍

            char_pixel_height = 80  # 原16像素 * 5倍

            return (width * char_pixel_width // 8, height * char_pixel_height // 8)

        except Exception:
            # 如果计算失败，返回估算值
            return (len(text) * 16, 16)

    def preview_font_sizes(
        self,
        text: str,
        available_fonts: List[str] = None,
        font_size: int = 4
    ) -> Dict[str, Dict[str, Any]]:
        """
        预览不同字体大小的效果

        Returns:
            字体预览信息字典
        """
        if available_fonts is None:
            available_fonts = ["7px", "9px"]

        previews = {}

        for font_name in available_fonts:
            try:
                # 为不同字体使用不同的示例文本展示字体特征
                if font_name == "7px":
                    sample_text = "精细"  # 精细字体用中文展示
                elif font_name == "9px":
                    sample_text = "粗壮"  # 粗壮字体用中文展示
                else:
                    sample_text = text[:2] if len(text) > 2 else text  # 其他字体用原文本前2字

                sample_image = self.render_text_to_image(
                    sample_text,
                    font_name=font_name,
                    background_type="custom",
                    background_color=(45, 55, 72),  # 深灰色背景
                    target_width=300,  # 增大预览宽度
                    target_height=120,  # 增大预览高度
                    font_size=max(font_size, 2)  # 预览至少使用2倍缩放
                )

                width, height = self.get_text_dimensions(text, font_name)

                previews[font_name] = {
                    "sample_image": sample_image,
                    "full_size": (width, height),
                    "font_spec": self.registry.get(font_name).__dict__ if hasattr(self.registry.get(font_name), '__dict__') else {}
                }

            except Exception as e:
                previews[font_name] = {
                    "error": str(e)
                }

        return previews