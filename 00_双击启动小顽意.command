#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$PWD/runtime:$PWD/.venv/bin:/opt/homebrew/bin:$PATH"
if [ ! -x .venv/bin/python ]; then
  echo "首次运行，正在创建 Python 运行环境..."
  python3 -m venv .venv
fi
if ! .venv/bin/python -c "import numpy, cv2, PIL, requests" 2>/dev/null; then
  echo "正在通过国内镜像快速安装依赖库..."
  .venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple numpy pillow opencv-python requests
  .venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple onnxruntime 2>/dev/null || true
fi
runtime_root="$(.venv/bin/python -c 'import sys; print(sys.base_prefix)')"
for version in 9.0 8.6; do
  if [ -f "$runtime_root/lib/tcl$version/init.tcl" ]; then
    export TCL_LIBRARY="$runtime_root/lib/tcl$version"
  fi
  if [ -f "$runtime_root/lib/tk$version/tk.tcl" ]; then
    export TK_LIBRARY="$runtime_root/lib/tk$version"
  fi
done
exec .venv/bin/python -B -X utf8 studio.py "$@"
