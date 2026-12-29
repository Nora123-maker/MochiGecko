#!/bin/bash
# One-time macOS packager. The resulting app needs no Python or pip on users' Macs.
set -euo pipefail
cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then
  echo "只能在 macOS 构建真正的 Mac 应用；Linux 不支持交叉打包。" >&2; exit 1
fi
PYTHON="${MOCHI_BUILD_PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null; then
  echo "构建者需 Python 3.9–3.13（推荐 3.12）；使用最终 App 的人不需要安装 Python。" >&2; exit 1
fi
ARCH=$("$PYTHON" -c "import platform; print(platform.machine())")
TARGET="${MOCHI_TARGET_ARCH:-$ARCH}"
if [[ "$TARGET" != arm64 && "$TARGET" != x86_64 ]]; then
  echo "不支持的架构：$TARGET" >&2; exit 1
fi
if [[ "$ARCH" != "$TARGET" ]]; then
  echo "请使用目标架构 $TARGET 的本机 Python；当前解释器为 $ARCH。" >&2; exit 1
fi
VERSION=$("$PYTHON" -c 'from pathlib import Path; import re
m = re.search(r"Mochi 守宫桌宠 v(\d+\.\d+\.\d+)", Path("mochi/app.py").read_text(encoding="utf-8"))
assert m, "App version not found"; print(m.group(1))')
if [[ -n "${MOCHI_NOTARY_PROFILE:-}" && -z "${MOCHI_CODESIGN_IDENTITY:-}" ]]; then
  echo "公证必须使用明确指定的现有 Developer ID Application 签名身份。" >&2; exit 1
fi
if [[ -n "${MOCHI_CODESIGN_IDENTITY:-}" && "${MOCHI_CODESIGN_IDENTITY}" != "Developer ID Application:"* ]]; then
  echo "分发签名仅接受已有 Developer ID Application 身份。" >&2; exit 1
fi

# Separate build environment; source-run .venv is left untouched.
mkdir -p build dist
STAGE=$(mktemp -d "$PWD/build/release-$TARGET.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
VENV="$PWD/.build-venv-$TARGET"
if [[ ! -x "$VENV/bin/python" ]]; then "$PYTHON" -m venv "$VENV"; fi
BUILD_PY="$VENV/bin/python"
if [[ $("$BUILD_PY" -c "import platform; print(platform.machine())") != "$TARGET" ]]; then
  echo "构建虚拟环境架构不符，请选择新的构建目录。" >&2; exit 1
fi
"$BUILD_PY" -m pip install --upgrade --only-binary=:all: pip
"$BUILD_PY" -m pip install --only-binary=:all: -r requirements.txt 'pyinstaller>=6,<7'
# Fail early on runtime import errors (notably Python 3.9 annotations).
"$BUILD_PY" -c "import mochi.app"
"$BUILD_PY" -m unittest discover -s tests -q

# Original Mochi artwork as Finder icon. Generate during build, no downloads.
export MOCHI_BUILD_ICON="$STAGE/MochiGecko.icns"
"$BUILD_PY" - <<'PY'
import os
from PIL import Image
im = Image.open('mochi/assets/leopard/idle/00.png').convert('RGBA')
im = im.crop(im.getbbox())
im.thumbnail((790, 790), Image.Resampling.LANCZOS) if max(im.size) > 790 else None
ratio = 790 / max(im.size)
im = im.resize((round(im.width * ratio), round(im.height * ratio)), Image.Resampling.LANCZOS)
icon = Image.new('RGBA', (1024, 1024))
icon.alpha_composite(im, ((1024-im.width)//2, (1024-im.height)//2))
icon.save(os.environ['MOCHI_BUILD_ICON'], format='ICNS')
PY
export MOCHI_BUILD_NOTICES="$STAGE/licenses"
"$BUILD_PY" tools/collect_notices.py "$MOCHI_BUILD_NOTICES"
export MOCHI_TARGET_ARCH="$TARGET" MOCHI_BUILD_VERSION="$VERSION"
"$BUILD_PY" -m PyInstaller --noconfirm --clean \
  --distpath "$STAGE/dist" --workpath "$STAGE/work" MochiGecko.spec

APP="$STAGE/dist/MochiGecko.app"
EXE="$APP/Contents/MacOS/MochiGecko"
ZIP_NAME="MochiGecko-v$VERSION-macos-$TARGET.zip"
ZIP="$STAGE/$ZIP_NAME"
[[ -x "$EXE" ]]
file "$EXE" | grep -q "$TARGET"
codesign --verify --deep --strict "$APP"
"$BUILD_PY" - "$APP" "$VERSION" <<'PY'
import plistlib, sys
from pathlib import Path
app = Path(sys.argv[1])
p = plistlib.loads((app/'Contents/Info.plist').read_bytes())
assert p['CFBundleIdentifier'] == 'com.mochigecko.desktop'
assert p['CFBundleShortVersionString'] == p['CFBundleVersion'] == sys.argv[2]
assert p['LSUIElement'] and p['LSMinimumSystemVersion'] == '13.0'
PY

# A ZIP made with ditto keeps framework symlinks and application metadata.
ditto -c -k --sequesterRsrc --keepParent "$APP" "$ZIP"

# Optional only when a builder has explicitly supplied their existing signing
# identity and notary keychain profile. Never creates/imports credentials.
if [[ -n "${MOCHI_NOTARY_PROFILE:-}" ]]; then
  xcrun notarytool submit "$ZIP" --keychain-profile "$MOCHI_NOTARY_PROFILE" --wait --output-format json > "$STAGE/notary.json"
  "$BUILD_PY" - "$STAGE/notary.json" <<'PY'
import json,sys
with open(sys.argv[1]) as f:
    result=json.load(f)
assert result.get('status')=='Accepted', 'Notarization not accepted; no notarized archive produced'
PY
  xcrun stapler staple "$APP"
  xcrun stapler validate "$APP"
  codesign --verify --deep --strict "$APP"
  spctl --assess --type execute "$APP"
  rm "$ZIP"
  ditto -c -k --sequesterRsrc --keepParent "$APP" "$ZIP"
fi

# Verify the *distributed* extracted app, not only the build directory.
mkdir "$STAGE/verify"
ditto -x -k "$ZIP" "$STAGE/verify"
VERIFIED_APP="$STAGE/verify/MochiGecko.app"
codesign --verify --deep --strict "$VERIFIED_APP"
# No venv/Python on PATH; the frozen launcher must import native frameworks
# and render bundled assets without starting the GUI or reading any input.
env -u PYTHONHOME -u PYTHONPATH PATH=/usr/bin:/bin \
  "$VERIFIED_APP/Contents/MacOS/MochiGecko" --bundle-smoke-test "$STAGE/smoke.json"
"$BUILD_PY" - "$STAGE/smoke.json" "$TARGET" <<'PY'
import json,sys
from pathlib import Path
report=json.loads(Path(sys.argv[1]).read_text())
assert report['frozen'] and report['architecture']==sys.argv[2]
assert len(report['frames'])==15 and '.app/Contents/MacOS/' in report['executable']
print('Standalone smoke check:', report['architecture'], report['python'], len(report['frames']), 'rendered frames')
PY

# Keep the existing working build until the new archive passed all checks.
if [[ -e dist/MochiGecko.app ]]; then
  mkdir -p build/previous
  mv dist/MochiGecko.app "build/previous/MochiGecko-$(date +%Y%m%d-%H%M%S)-$$.app"
fi
mv "$APP" dist/MochiGecko.app
mv "$ZIP" "dist/$ZIP_NAME"
(
  cd dist
  shasum -a 256 "$ZIP_NAME" > "$ZIP_NAME.sha256"
)
cp "$STAGE/smoke.json" "dist/MochiGecko-v$VERSION-$TARGET-smoke.json"
echo "构建并验证完成：dist/MochiGecko.app"
echo "可分享的独立包：dist/$ZIP_NAME"
if [[ -z "${MOCHI_NOTARY_PROFILE:-}" ]]; then
  echo "开发预览：未做 Apple 公证；不能保证下载后通过 Gatekeeper。请勿关闭系统安全保护。"
fi
echo "最终用户不需要 Python、pip 或终端；解压后由 Finder 打开 App。"
if [[ "${MOCHI_NO_OPEN:-0}" != 1 && "${CI:-}" != true ]]; then open dist; fi
