#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then echo "需要 macOS。"; exit 1; fi
if ! command -v python3 >/dev/null; then
  echo "需要 Python 3.9–3.13。建议从 python.org 安装 Python 3.12。"; exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import AppKit, Quartz, PIL, importlib.metadata as m; assert all(m.version(p)=="11.1" for p in ("pyobjc-core","pyobjc-framework-Cocoa","pyobjc-framework-Quartz"))' >/dev/null 2>&1; then
  .venv/bin/python -m pip install --upgrade --only-binary=:all: pip
  if ! .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt; then
    echo "依赖安装失败；不会回退到源码编译。请确认 Python 3.9–3.13、联网及 PyPI 可访问。"
    exit 1
  fi
fi
exec .venv/bin/python -m mochi
