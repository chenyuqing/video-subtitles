from __future__ import annotations

import os
import tempfile
import json
import logging
import base64
from io import BytesIO
from typing import List, Dict, Any, Optional
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
import uvicorn

# 本地模块导入
from .config import settings
from ..srt_parser.parser import SRTParser
from ..srt_parser.mode_processor import ModeProcessor, ProcessingMode
from ..layout.grid_layout import create_layout_manager
from ..video_processor.compositor import (
    SubtitleVideoCompositor,
    create_video_config,
    create_render_config
)
from ..subtitle_engine.video_render import VideoSubtitleRenderer

# 配置日志
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# 创建 FastAPI 应用
app = FastAPI(
    title=settings.site_title + " API",
    description=settings.site_description,
    version="0.1.0",
    debug=settings.debug
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 配置静态文件服务
if settings.web_path.exists():
    app.mount("/static", StaticFiles(directory=str(settings.web_path)), name="static")

# 全局变量
fonts_dir = settings.fonts_path


class VideoConfig(BaseModel):
    """视频配置模型"""
    aspect_ratio: str = "9:16"
    resolution: str = "1080x1920"
    background_type: str = "transparent"
    font_name: str = "7px"
    palette: str = "grad-blue"
    style: str = "block"
    pixel_width: str = "h"
    fontSize: int = 4  # 字体缩放倍数
    mode: str = "smart"


class GenerationTask(BaseModel):
    """生成任务模型"""
    task_id: str
    status: str
    progress: float = 0.0
    result_path: Optional[str] = None
    error: Optional[str] = None


# 任务存储（生产环境中应使用数据库）
tasks: Dict[str, GenerationTask] = {}


@app.get("/")
async def root():
    """首页"""
    if settings.web_path.exists():
        return FileResponse(str(settings.web_path / "index.html"))
    return {
        "message": settings.site_title + " API",
        "description": settings.site_description,
        "version": "0.1.0",
        "endpoints": {
            "web_ui": "/",
            "analyze_srt": "/api/analyze-srt",
            "preview_fonts": "/api/preview-fonts",
            "generate_video": "/api/generate-video",
            "health": "/api/health"
        }
    }


@app.get("/style.css")
async def get_css():
    """CSS文件"""
    css_path = settings.web_path / "style.css"
    if css_path.exists():
        return FileResponse(str(css_path), media_type="text/css")
    raise HTTPException(status_code=404, detail="CSS file not found")


@app.get("/script.js")
async def get_js():
    """JavaScript文件"""
    js_path = settings.web_path / "script.js"
    if js_path.exists():
        return FileResponse(str(js_path), media_type="application/javascript")
    raise HTTPException(status_code=404, detail="JS file not found")


@app.post("/api/analyze-srt")
async def analyze_srt(file: UploadFile = File(...)):
    """分析 SRT 文件"""
    try:
        # 检查功能开关
        if not settings.enable_upload:
            raise HTTPException(status_code=503, detail="文件上传功能已禁用")

        # 验证文件类型
        if not file.filename.lower().endswith('.srt'):
            raise HTTPException(status_code=400, detail="只支持 SRT 文件")

        # 检查文件大小
        content = await file.read()
        file_size_mb = len(content) / (1024 * 1024)
        if file_size_mb > settings.max_upload_size:
            raise HTTPException(
                status_code=400,
                detail=f"文件大小超出限制 ({file_size_mb:.1f}MB > {settings.max_upload_size}MB)"
            )

        # 解码文件内容
        content_str = content.decode('utf-8', errors='ignore')

        # 解析 SRT
        parser = SRTParser()
        subtitles = parser.parse_content(content_str)

        if not subtitles:
            raise HTTPException(status_code=400, detail="SRT 文件为空或格式错误")

        # 分析 SRT
        analysis = parser.analyze()
        report = parser.export_analysis_report()

        logger.info(f"Successfully analyzed SRT file: {file.filename}")
        return report

    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="文件编码错误，请使用 UTF-8 编码")
    except Exception as e:
        logger.error(f"SRT analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@app.post("/api/preview-fonts")
async def preview_fonts(
    file: UploadFile = File(...),
    config: str = Form(...)
):
    """预览字体效果"""
    try:
        # 解析配置
        config_data = json.loads(config)

        # 读取 SRT 内容
        content = await file.read()
        content_str = content.decode('utf-8', errors='ignore')

        # 解析 SRT 获取示例文本
        parser = SRTParser()
        subtitles = parser.parse_content(content_str)

        if not subtitles:
            raise HTTPException(status_code=400, detail="SRT 文件为空")

        # 获取前几个字幕作为预览
        sample_text = " ".join([sub.text for sub in subtitles[:3]])[:20]

        # 创建渲染器
        renderer = VideoSubtitleRenderer(str(fonts_dir))

        # 预览不同字体
        available_fonts = ["7px", "9px"]
        font_size = config_data.get('fontSize', 4)  # 获取字体大小，默认4x
        if isinstance(font_size, str):
            font_size = int(font_size)
        previews = renderer.preview_font_sizes(sample_text, available_fonts, font_size)

        # 转换为可序列化的格式
        result = {}
        for font_name, preview_data in previews.items():
            if "error" in preview_data:
                result[font_name] = {"error": preview_data["error"]}
            else:
                # 将PIL图像转换为base64编码
                sample_image_base64 = None
                if "sample_image" in preview_data and preview_data["sample_image"] is not None:
                    img = preview_data["sample_image"]
                    buffer = BytesIO()
                    img.save(buffer, format='PNG')
                    img_data = buffer.getvalue()
                    sample_image_base64 = base64.b64encode(img_data).decode('utf-8')

                result[font_name] = {
                    "full_size": preview_data["full_size"],
                    "font_spec": preview_data.get("font_spec", {}),
                    "sample_image_base64": sample_image_base64
                }

        return result

    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="配置格式错误")
    except Exception as e:
        logger.error(f"Font preview failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"预览失败: {str(e)}")


@app.post("/api/generate-video")
async def generate_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    config: str = Form(...)
):
    """生成字幕视频"""
    try:
        # 解析配置
        config_data = json.loads(config)
        video_config_data = VideoConfig(**config_data)

        # 生成任务ID
        import uuid
        task_id = str(uuid.uuid4())

        # 创建任务
        task = GenerationTask(task_id=task_id, status="started")
        tasks[task_id] = task

        # 读取文件内容
        content = await file.read()
        content_str = content.decode('utf-8', errors='ignore')

        # 保存文件内容到临时文件
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.srt', delete=False, encoding='utf-8') as temp_file:
            temp_file.write(content_str)
            temp_file_path = temp_file.name

        # 异步处理视频生成（传递临时文件路径）
        background_tasks.add_task(
            process_video_generation,
            task_id,
            temp_file_path,
            video_config_data
        )

        # 返回任务状态端点
        return {"task_id": task_id, "status_url": f"/api/task-status/{task_id}"}

    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="配置格式错误")
    except Exception as e:
        logger.error(f"Video generation request failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"请求失败: {str(e)}")


async def process_video_generation(
    task_id: str,
    file_path: str,
    config: VideoConfig
):
    """处理视频生成（后台任务）"""
    try:
        task = tasks[task_id]
        task.status = "processing"
        task.progress = 10.0

        # 读取临时文件
        with open(file_path, 'r', encoding='utf-8') as f:
            content_str = f.read()

        # 清理临时文件
        try:
            os.unlink(file_path)
        except:
            pass

        # 解析 SRT
        parser = SRTParser()
        subtitles = parser.parse_content(content_str)
        task.progress = 20.0

        # 解析分辨率
        width, height = map(int, config.resolution.split('x'))

        # 创建布局管理器
        layout_manager = create_layout_manager(width, height, config.aspect_ratio)
        task.progress = 30.0

        # 创建模式处理器
        mode_processor = ModeProcessor(layout_manager)

        # 处理字幕布局
        processing_mode = ProcessingMode(config.mode)
        placements = mode_processor.process_subtitles(subtitles, processing_mode)
        task.progress = 50.0

        # 计算视频时长
        if placements:
            duration = max(p.end_time for p in placements)
        else:
            duration = 10.0  # 默认10秒

        # 创建配置
        video_config = create_video_config(
            width=width,
            height=height,
            duration=duration,
            background_type=config.background_type
        )

        render_config = create_render_config(
            font_name=config.font_name,
            palette=config.palette,
            style=config.style,
            font_size=config.fontSize
        )

        task.progress = 60.0

        # 创建视频合成器
        compositor = SubtitleVideoCompositor(str(fonts_dir))

        # 生成视频
        def progress_callback(progress: float):
            task.progress = 60.0 + (progress * 40.0)

        output_path = compositor.create_subtitle_video(
            placements=placements,
            video_config=video_config,
            render_config=render_config,
            progress_callback=progress_callback
        )

        task.progress = 100.0
        task.status = "completed"
        task.result_path = output_path

        logger.info(f"Video generation completed for task {task_id}")

    except Exception as e:
        logger.error(f"Video generation failed for task {task_id}: {str(e)}")
        task.status = "failed"
        task.error = str(e)


@app.get("/api/task-status/{task_id}")
async def get_task_status(task_id: str):
    """获取任务状态"""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = tasks[task_id]
    result = {
        "task_id": task.task_id,
        "status": task.status,
        "progress": task.progress
    }

    if task.error:
        result["error"] = task.error

    if task.result_path and task.status == "completed":
        result["download_url"] = f"/api/download/{task_id}"

    return result


@app.get("/api/download/{task_id}")
async def download_result(task_id: str):
    """下载生成的视频"""
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = tasks[task_id]

    if task.status != "completed" or not task.result_path:
        raise HTTPException(status_code=400, detail="任务未完成或结果不存在")

    if not os.path.exists(task.result_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    # 返回文件
    def iterfile(file_path: str):
        with open(file_path, "rb") as file:
            yield from file

    return StreamingResponse(
        iterfile(task.result_path),
        media_type="video/mp4",
        headers={"Content-Disposition": f"attachment; filename=subtitle_{task_id}.mp4"}
    )


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "config": {
            "api_port": settings.api_port,
            "frontend_port": settings.frontend_port,
            "debug": settings.debug,
            "max_upload_size": settings.max_upload_size,
            "max_video_duration": settings.max_video_duration,
            "max_concurrent_tasks": settings.max_concurrent_tasks
        },
        "features": {
            "upload_enabled": settings.enable_upload,
            "preview_enabled": settings.enable_preview,
            "background_tasks_enabled": settings.enable_background_tasks
        },
        "directories": {
            "fonts_dir_exists": fonts_dir.exists(),
            "temp_dir_exists": settings.temp_path.exists(),
            "web_dir_exists": settings.web_path.exists()
        },
        "available_fonts": list_available_fonts(),
        "version": "0.1.0"
    }


def list_available_fonts() -> List[str]:
    """列出可用字体"""
    try:
        fonts_json = fonts_dir / "fonts.json"
        if fonts_json.exists():
            with open(fonts_json, 'r', encoding='utf-8') as f:
                fonts_data = json.load(f)
                return [font["name"] for font in fonts_data.get("fonts", [])]
    except Exception:
        pass
    return ["7px", "9px"]  # 默认字体


# 启动函数
def main():
    """启动服务器"""
    logger.info(f"启动 {settings.site_title}")
    logger.info(f"配置文件: .env")
    logger.info(f"API端口: {settings.api_port}")
    logger.info(f"前端端口: {settings.frontend_port}")
    logger.info(f"调试模式: {settings.debug}")

    # 显示配置警告
    warnings = settings.validate_config()
    for warning in warnings:
        logger.warning(f"配置警告: {warning}")

    uvicorn_config = settings.get_uvicorn_config()
    uvicorn.run(
        "src.api.main:app",
        **uvicorn_config
    )


if __name__ == "__main__":
    main()