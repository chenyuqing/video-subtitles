from __future__ import annotations

import os
import json
from typing import List, Optional
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用配置类"""

    # 服务器配置
    api_port: int = Field(8066, env="API_PORT")
    frontend_port: int = Field(3066, env="FRONTEND_PORT")
    host: str = Field("0.0.0.0", env="HOST")

    # 开发环境配置
    debug: bool = Field(True, env="DEBUG")
    reload: bool = Field(True, env="RELOAD")
    log_level: str = Field("INFO", env="LOG_LEVEL")

    # 文件路径配置
    fonts_dir: str = Field("fonts", env="FONTS_DIR")
    temp_dir: str = Field("/tmp/oh-my-logo-video", env="TEMP_DIR")
    max_upload_size: int = Field(50, env="MAX_UPLOAD_SIZE")  # MB

    # 视频处理配置
    default_fps: int = Field(30, env="DEFAULT_FPS")
    max_video_duration: int = Field(600, env="MAX_VIDEO_DURATION")  # 秒
    video_quality: str = Field("medium", env="VIDEO_QUALITY")

    # 安全配置
    cors_origins: str = Field(
        '["http://localhost:3066", "http://localhost:8066", "http://127.0.0.1:3066", "http://127.0.0.1:8066"]',
        env="CORS_ORIGINS"
    )
    api_key: Optional[str] = Field(None, env="API_KEY")

    # 功能开关
    enable_upload: bool = Field(True, env="ENABLE_UPLOAD")
    enable_preview: bool = Field(True, env="ENABLE_PREVIEW")
    enable_background_tasks: bool = Field(True, env="ENABLE_BACKGROUND_TASKS")
    max_concurrent_tasks: int = Field(3, env="MAX_CONCURRENT_TASKS")

    # 缓存配置
    cache_expire_time: int = Field(3600, env="CACHE_EXPIRE_TIME")  # 秒
    enable_cache: bool = Field(True, env="ENABLE_CACHE")

    # 字体配置
    default_font: str = Field("7px", env="DEFAULT_FONT")
    default_palette: str = Field("grad-blue", env="DEFAULT_PALETTE")
    default_style: str = Field("block", env="DEFAULT_STYLE")

    # UI 配置
    site_title: str = Field("oh-my-logo 视频字幕生成器", env="SITE_TITLE")
    site_description: str = Field("将中日韩文本渲染为像素风格 ASCII 艺术字幕", env="SITE_DESCRIPTION")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @property
    def cors_origins_list(self) -> List[str]:
        """获取 CORS 允许的源列表"""
        try:
            return json.loads(self.cors_origins)
        except json.JSONDecodeError:
            return ["*"]

    @property
    def fonts_path(self) -> Path:
        """获取字体目录的绝对路径"""
        base_dir = Path(__file__).parent.parent.parent
        return (base_dir / self.fonts_dir).resolve()

    @property
    def temp_path(self) -> Path:
        """获取临时目录的绝对路径"""
        path = Path(self.temp_dir)
        if not path.is_absolute():
            base_dir = Path(__file__).parent.parent.parent
            path = base_dir / path
        return path.resolve()

    @property
    def web_path(self) -> Path:
        """获取 Web 目录的绝对路径"""
        base_dir = Path(__file__).parent.parent.parent
        return (base_dir / "web").resolve()

    def ensure_directories(self):
        """确保必要的目录存在"""
        try:
            # 创建临时目录
            self.temp_path.mkdir(parents=True, exist_ok=True)

            # 检查字体目录
            if not self.fonts_path.exists():
                raise FileNotFoundError(f"字体目录不存在: {self.fonts_path}")

        except Exception as e:
            raise RuntimeError(f"目录初始化失败: {e}")

    def validate_config(self) -> List[str]:
        """验证配置并返回警告信息"""
        warnings = []

        # 检查端口冲突
        if self.api_port == self.frontend_port:
            warnings.append(f"API端口和前端端口相同: {self.api_port}")

        # 检查端口范围
        if not (1024 <= self.api_port <= 65535):
            warnings.append(f"API端口超出有效范围: {self.api_port}")

        # 检查文件大小限制
        if self.max_upload_size > 1024:  # 超过1GB
            warnings.append(f"上传文件大小限制过大: {self.max_upload_size}MB")

        # 检查视频时长
        if self.max_video_duration > 3600:  # 超过1小时
            warnings.append(f"最大视频时长过长: {self.max_video_duration}秒")

        # 检查并发任务数
        if self.max_concurrent_tasks > 10:
            warnings.append(f"最大并发任务数过多: {self.max_concurrent_tasks}")

        return warnings

    def get_log_config(self) -> dict:
        """获取日志配置"""
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                },
            },
            "handlers": {
                "default": {
                    "formatter": "default",
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stdout",
                },
            },
            "root": {
                "level": self.log_level,
                "handlers": ["default"],
            },
        }

    def get_uvicorn_config(self) -> dict:
        """获取 Uvicorn 配置"""
        return {
            "host": self.host,
            "port": self.api_port,
            "reload": self.reload and self.debug,
            "log_level": self.log_level.lower(),
            "access_log": self.debug,
        }


# 全局配置实例
settings = Settings()

# 验证配置
try:
    settings.ensure_directories()
    warnings = settings.validate_config()
    if warnings:
        import logging
        logger = logging.getLogger(__name__)
        for warning in warnings:
            logger.warning(f"配置警告: {warning}")
except Exception as e:
    import logging
    logger = logging.getLogger(__name__)
    logger.error(f"配置初始化失败: {e}")
    raise