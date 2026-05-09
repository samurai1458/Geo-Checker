#!/bin/bash
# GEO Checker 启动脚本
cd "$(dirname "$0")"

# 检查 DISPLAY 环境变量（Linux 需要）
if [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ]; then
    export DISPLAY=:0
fi

python3.11 main.py
