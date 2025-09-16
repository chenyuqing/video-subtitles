#!/usr/bin/env python3
"""
基础功能测试脚本
测试 oh-my-logo 视频字幕生成器的核心功能
"""

import sys
import os
from pathlib import Path

# 添加源代码路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_srt_parser():
    """测试 SRT 解析器"""
    print("🧪 测试 SRT 解析器...")

    try:
        from srt_parser.parser import SRTParser

        # 测试解析示例 SRT 文件
        parser = SRTParser()
        sample_srt = Path("examples/sample.srt")

        if sample_srt.exists():
            subtitles = parser.parse_file(str(sample_srt))
            print(f"✅ 成功解析 {len(subtitles)} 条字幕")

            # 分析 SRT
            analysis = parser.analyze()
            print(f"✅ 分析完成: {analysis.total_subtitles} 条字幕, {analysis.overlap_count} 处重叠")

            return True
        else:
            print("❌ 示例 SRT 文件不存在")
            return False

    except Exception as e:
        print(f"❌ SRT 解析器测试失败: {e}")
        return False

def test_layout_system():
    """测试九宫格布局系统"""
    print("🧪 测试九宫格布局系统...")

    try:
        from layout.grid_layout import create_layout_manager

        # 创建布局管理器
        layout_manager = create_layout_manager(1080, 1920, "9:16")

        # 测试位置分配
        subtitle_positions = layout_manager.get_subtitle_positions()
        print(f"✅ 获取到 {len(subtitle_positions)} 个字幕位置")

        # 测试布局统计
        stats = layout_manager.get_layout_stats()
        print(f"✅ 布局统计: {stats['grid_info']['aspect_ratio']}")

        return True

    except Exception as e:
        print(f"❌ 布局系统测试失败: {e}")
        return False

def test_video_renderer():
    """测试视频渲染器"""
    print("🧪 测试视频渲染器...")

    try:
        from subtitle_engine.video_render import VideoSubtitleRenderer

        fonts_dir = Path("fonts")
        if not fonts_dir.exists():
            print("❌ 字体目录不存在")
            return False

        renderer = VideoSubtitleRenderer(str(fonts_dir))

        # 测试文本渲染
        test_text = "你好世界"
        image = renderer.render_text_to_image(
            text=test_text,
            font_name="7px",
            palette="grad-blue",
            background_type="transparent"
        )

        print(f"✅ 成功渲染文本图像: {image.size}")

        # 测试字体预览
        previews = renderer.preview_font_sizes(test_text)
        print(f"✅ 生成字体预览: {len(previews)} 种字体")

        return True

    except Exception as e:
        print(f"❌ 视频渲染器测试失败: {e}")
        return False

def test_mode_processor():
    """测试模式处理器"""
    print("🧪 测试模式处理器...")

    try:
        from srt_parser.parser import SRTParser
        from srt_parser.mode_processor import ModeProcessor, ProcessingMode
        from layout.grid_layout import create_layout_manager

        # 解析示例 SRT
        parser = SRTParser()
        sample_srt = Path("examples/sample.srt")

        if not sample_srt.exists():
            print("❌ 示例 SRT 文件不存在")
            return False

        subtitles = parser.parse_content(sample_srt.read_text(encoding='utf-8'))

        # 创建布局管理器和模式处理器
        layout_manager = create_layout_manager(1080, 1920, "9:16")
        processor = ModeProcessor(layout_manager)

        # 测试智能模式
        placements = processor.process_subtitles(subtitles, ProcessingMode.SMART)
        print(f"✅ 智能模式处理: {len(placements)} 个字幕放置")

        # 测试分析功能
        analysis = parser.analyze()
        performance = processor.analyze_mode_performance(subtitles, placements)
        print(f"✅ 性能分析: 成功率 {performance['success_rate']:.2%}")

        return True

    except Exception as e:
        print(f"❌ 模式处理器测试失败: {e}")
        return False

def test_integration():
    """集成测试"""
    print("🧪 运行集成测试...")

    try:
        # 完整流程测试
        from srt_parser.parser import SRTParser
        from srt_parser.mode_processor import ModeProcessor, ProcessingMode
        from layout.grid_layout import create_layout_manager
        from video_processor.compositor import create_video_config, create_render_config

        # 1. 解析 SRT
        parser = SRTParser()
        sample_srt = Path("examples/sample.srt")

        if not sample_srt.exists():
            print("❌ 示例 SRT 文件不存在")
            return False

        subtitles = parser.parse_content(sample_srt.read_text(encoding='utf-8'))
        print(f"  📄 解析了 {len(subtitles)} 条字幕")

        # 2. 布局处理
        layout_manager = create_layout_manager(1080, 1920, "9:16")
        processor = ModeProcessor(layout_manager)
        placements = processor.process_subtitles(subtitles, ProcessingMode.SMART)
        print(f"  📐 生成了 {len(placements)} 个字幕放置")

        # 3. 创建配置
        video_config = create_video_config(1080, 1920, 20.0)
        render_config = create_render_config("7px", "grad-blue")
        print(f"  ⚙️ 创建了视频配置: {video_config.width}x{video_config.height}")

        print("✅ 集成测试通过，所有组件正常协作")
        return True

    except Exception as e:
        print(f"❌ 集成测试失败: {e}")
        return False

def main():
    """运行所有测试"""
    print("🚀 开始运行 oh-my-logo 视频字幕生成器测试")
    print("=" * 50)

    tests = [
        test_srt_parser,
        test_layout_system,
        test_video_renderer,
        test_mode_processor,
        test_integration
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        if test():
            passed += 1
        print()

    print("=" * 50)
    print(f"📊 测试结果: {passed}/{total} 通过")

    if passed == total:
        print("🎉 所有测试通过！项目基础功能正常")
        return 0
    else:
        print("⚠️ 部分测试失败，请检查错误信息")
        return 1

if __name__ == "__main__":
    exit(main())