# oh-my-logo 视频字幕生成器

基于 [oh-my-logo-CJK](https://github.com/Antonoko/oh-my-logo-CJK) 的视频字幕工具，将中日韩文本渲染为像素风格 ASCII 艺术字幕并合成到视频中。

## 特性

- 🎬 **视频字幕生成**：将 SRT 字幕文件转换为像素风格的字幕视频层
- 🎨 **像素艺术风格**：真正的像素网格渲染，直接从像素点生成图像
- 🌏 **CJK 支持**：完整支持中文、日文、韩文字符
- 📱 **多种视频比例**：支持 9:16（竖屏）和 16:9（横屏）
- 🎯 **智能布局**：九宫格布局系统，自动避免字幕冲突
- 🔧 **多种模式**：5种字幕显示模式适应不同场景
- 🎨 **丰富样式**：13种渐变色板和4种字幕样式
- 📏 **可调字体大小**：35px/45px基础字体 + 1x-10x缩放倍数
- 🔍 **实时预览**：配置变更时实时更新字体预览效果
- 🌟 **透明背景**：支持透明背景和绿幕背景输出
- 🖥️ **Web 界面**：简洁易用的 Web 操作界面

## 快速开始

### 环境要求

- Python 3.10+
- uv（推荐）或 pip

### 安装

```bash
# 克隆项目
git clone https://github.com/chenyuqing/video-subtitles.git
cd video-subtitles

# 使用 uv 安装依赖
uv sync

# 或使用 pip
pip install -e .
```

### 启动服务

```bash
# 启动 Web 服务
uv run python -m src.api.main

# 或直接运行
python -m src.api.main
```

服务启动后，访问 http://localhost:8066 即可使用 Web 界面。

## 使用指南

### 1. 上传 SRT 文件
- 支持拖拽上传或点击选择
- 自动验证文件格式和编码
- 显示文件基本信息

### 2. 查看分析结果
- **基本统计**：字幕总数、时长、语速等
- **重叠分析**：检测时间重叠的字幕
- **模式推荐**：基于分析结果推荐最适合的显示模式

### 3. 配置参数

#### 视频设置
- **纵横比**：9:16（竖屏）、16:9（横屏）
- **分辨率**：1080p、720p 等常见分辨率
- **背景类型**：透明、绿幕、自定义颜色

#### 字幕设置
- **字体**：35px（精细字体）、45px（粗壮字体）
- **字体缩放**：1x-10x 可调缩放倍数（默认4x）
- **色板**：13种渐变色板可选
- **样式**：block（3D）、shade（阴影）、simpleBlock、none
- **像素宽度**：半角、全角、混合模式

#### 显示模式
- **智能位置模式**：平衡同步性和可读性（推荐）
- **严格无重叠模式**：确保完整阅读，可能延迟
- **快节奏模式**：保持时间同步，适合快语速
- **压缩优化模式**：智能调整时间，适合密集对话
- **队列模式**：依次显示，信息完整

### 4. 预览和生成
- **实时预览**：字体和色板变更时自动更新预览
- **差异化预览**：不同字体显示不同示例文本（"精细"/"粗壮"）
- **智能缩放**：预览自动适配用户设置的字体缩放
- **视频预览**：生成完成后支持在线视频预览（正确显示纵横比）
- **一键生成**：后台异步生成，实时显示处理进度
- **便捷下载**：完成后直接下载MP4视频文件

## 九宫格布局

字幕在视频画面的九宫格布局中显示：

```
[1] [2] [3]
[4] [5] [6]  ← 字幕显示区域
[7] [8] [9]  ← 字幕显示区域
```

- 字幕仅在第2行和第3行显示（位置4-9）
- 智能算法自动分配位置避免冲突
- 支持最多6条字幕同时显示

## API 接口

### 分析 SRT 文件
```http
POST /api/analyze-srt
Content-Type: multipart/form-data

file: <srt-file>
```

### 生成字幕视频
```http
POST /api/generate-video
Content-Type: multipart/form-data

file: <srt-file>
config: <json-config>
```

### 查看任务状态
```http
GET /api/task-status/{task_id}
```

### 下载结果
```http
GET /api/download/{task_id}
```

## 配置说明

### 视频配置
```json
{
  "aspect_ratio": "9:16",
  "resolution": "1080x1920",
  "background_type": "transparent",
  "font_name": "7px",
  "fontSize": 4,
  "palette": "grad-blue",
  "style": "block",
  "pixel_width": "h",
  "mode": "smart"
}
```

### 字体大小系统

字体大小采用**基础字体 + 缩放倍数**的两级设置：

| 配置组合 | 实际大小 | 适用场景 |
|---------|---------|---------|
| 35px + 1x | 35px | 小字幕、密集文本 |
| 35px + 4x | 140px | 标准字幕（推荐） |
| 45px + 1x | 45px | 中等字幕 |
| 35px + 6x | 210px | 大标题字幕 |
| 45px + 6x | 270px | 粗壮大标题 |
| 45px + 10x | 450px | 超大展示标题 |

- **基础字体**：
  - `35px`：精细字体，线条清晰细腻
  - `45px`：粗壮字体，笔画厚重醒目
- **缩放倍数**：1x-10x，在基础字体上进一步放大

### 可用色板
- `grad-blue`：蓝色渐变（默认）
- `sunset`：日落色彩
- `dawn`：黎明蓝色
- `nebula`：紫色星云
- `ocean`：深海蓝色
- `fire`：火焰色彩
- `forest`：森林绿色
- `gold`：奢华金色
- `purple`：皇室紫色
- `mint`：清新薄荷
- `coral`：柔和珊瑚
- `matrix`：经典矩阵绿
- `mono`：单色模式

## 项目结构

```
oh-my-logo-video-subtitle/
├── docs/                   # 文档
├── src/
│   ├── subtitle_engine/    # 字幕渲染引擎
│   ├── layout/            # 九宫格布局系统
│   ├── srt_parser/        # SRT解析和模式处理
│   ├── video_processor/   # 视频合成
│   └── api/              # FastAPI后端
├── web/                   # Web前端界面
├── fonts/                 # 字体文件
├── examples/              # 示例文件
└── pyproject.toml         # 项目配置
```

## 开发

### 本地开发
```bash
# 安装开发依赖
uv sync --dev

# 启动开发服务器
uv run python -m src.api.main

# 运行测试
uv run pytest
```

### 添加新字体
1. 将字体文件放入 `fonts/` 目录
2. 更新 `fonts/fonts.json` 配置
3. 重启服务

### 添加新色板
在 `src/subtitle_engine/palettes.py` 中添加新的色板定义。

## 常见问题

### Q: 支持哪些视频格式输出？
A: 目前输出 MP4 格式，支持透明背景（PNG编码）和标准编码。

### Q: 字幕文件编码问题？
A: 请使用 UTF-8 编码保存 SRT 文件，程序会自动处理编码问题。

### Q: 如何处理字幕重叠？
A: 程序提供5种模式处理重叠，推荐使用"智能位置模式"自动处理。

### Q: 支持自定义字体吗？
A: 目前支持项目内置的像素字体，未来版本会支持自定义字体上传。

## 许可证

MIT License - 详见 LICENSE 文件

## 致谢

- 基于 [oh-my-logo-CJK](https://github.com/Antonoko/oh-my-logo-CJK) 项目
- 使用 [丁卯点阵体](https://3type.cn/fonts/dinkie_bitmap/) demo 版字体
- 灵感来源于 [oh-my-logo](https://github.com/shinshin86/oh-my-logo)