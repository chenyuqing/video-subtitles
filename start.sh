#!/bin/bash

# oh-my-logo 视频字幕生成器启动脚本

set -e

echo "🚀 启动 oh-my-logo 视频字幕生成器"
echo "=================================="

# 获取脚本所在的绝对路径
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "📁 项目目录: $SCRIPT_DIR"

# 切换到项目目录
cd "$SCRIPT_DIR"

# 读取环境变量配置
if [[ -f ".env" ]]; then
    echo "📋 读取配置文件: .env"
    # 读取 API 端口
    API_PORT=$(grep "^API_PORT=" .env | cut -d'=' -f2 | tr -d ' ')
    FRONTEND_PORT=$(grep "^FRONTEND_PORT=" .env | cut -d'=' -f2 | tr -d ' ')
    HOST=$(grep "^HOST=" .env | cut -d'=' -f2 | tr -d ' ')

    # 设置默认值
    API_PORT=${API_PORT:-8066}
    FRONTEND_PORT=${FRONTEND_PORT:-3066}
    HOST=${HOST:-0.0.0.0}

    echo "🌐 API 端口: $API_PORT"
    echo "🖥️ 前端端口: $FRONTEND_PORT"
    echo "🏠 服务器地址: $HOST"
else
    echo "⚠️ 未找到 .env 文件，使用默认配置"
    echo "💡 复制 .env.example 为 .env 来自定义配置"
    API_PORT=8066
    FRONTEND_PORT=3066
    HOST=0.0.0.0
fi

# 检查 Python 版本
if ! command -v python3 &> /dev/null; then
    echo "❌ 错误: 未找到 Python 3"
    exit 1
fi

PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "🐍 Python 版本: $PYTHON_VERSION"

# 检查是否满足最低版本要求
if [[ $(echo "$PYTHON_VERSION 3.10" | awk '{print ($1 >= $2)}') -eq 0 ]]; then
    echo "⚠️ 警告: 推荐使用 Python 3.10 或更高版本"
fi

# 检查端口是否被占用
check_port() {
    local port=$1
    local name=$2
    if lsof -i :$port >/dev/null 2>&1; then
        echo "⚠️ 警告: $name 端口 $port 已被占用"
        echo "💡 可以修改 .env 文件中的端口配置，或使用以下命令结束占用进程："
        echo "   sudo lsof -ti:$port | xargs kill -9"
        return 1
    fi
    return 0
}

echo "🔍 检查端口可用性..."
check_port $API_PORT "API"

# 检查依赖管理工具
if command -v uv &> /dev/null; then
    echo "📦 使用 uv 管理依赖"

    # 检查是否已经初始化
    if [[ ! -f "uv.lock" ]]; then
        echo "🔧 初始化项目依赖..."
        uv sync
    fi

    # 启动服务
    echo "🌐 启动 Web 服务器..."
    echo "📱 访问地址: http://$HOST:$API_PORT"
    uv run python -m src.api.main

elif command -v pip &> /dev/null; then
    echo "📦 使用 pip 管理依赖"

    # 检查虚拟环境
    if [[ -z "$VIRTUAL_ENV" ]]; then
        echo "⚠️ 建议在虚拟环境中运行"
        echo "💡 创建虚拟环境: python3 -m venv venv && source venv/bin/activate"
    fi

    # 安装依赖
    echo "🔧 安装项目依赖..."
    pip install -e .

    # 启动服务
    echo "🌐 启动 Web 服务器..."
    echo "📱 访问地址: http://$HOST:$API_PORT"
    python -m src.api.main

else
    echo "❌ 错误: 未找到 uv 或 pip"
    echo "💡 请安装 uv: curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi