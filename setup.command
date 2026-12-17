#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [ "$(uname -m)" != arm64 ]; then
  echo "请用原生 Apple 芯片终端运行（arm64）。"
  exit 1
fi
if [ ! -f dino.onnx ]; then
  model_tmp=$(mktemp ./dino.XXXXXXXX)
  trap 'rm -f "$model_tmp"' EXIT
  curl -fL --retry 3 https://raw.githubusercontent.com/Theww-w/h3-video-studio-mac/bcf50bae308552428d9f3a0fb68d55c3fc816dae/dino.onnx -o "$model_tmp"
  echo "83141175ec78b4ff9a2bb58a4c7c264ba0054d1c2e122e5a8114b79a8d4179ea  $model_tmp" | shasum -a 256 -c -
  mv "$model_tmp" dino.onnx
fi
brew=/opt/homebrew/bin/brew
if [ ! -x "$brew" ]; then
  echo "请先按 https://brew.sh/ 的说明安装 Apple 芯片版 Homebrew，再运行此脚本。"
  exit 1
fi
export PATH="/opt/homebrew/bin:$PATH"
"$brew" install python@3.13 python-tk@3.13 ffmpeg yt-dlp
/opt/homebrew/bin/python3.13 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: numpy==2.2.6 Pillow==11.3.0 opencv-python-headless==4.11.0.86 onnxruntime==1.22.1 playwright==1.58.0
.venv/bin/python -B -c 'import platform, tkinter, cv2, PIL, onnxruntime; assert platform.machine() == "arm64"; print("依赖检查通过")'
ffmpeg -hide_banner -encoders 2>/dev/null | grep libx264
echo "安装完成。执行 bash start.command 启动。"
