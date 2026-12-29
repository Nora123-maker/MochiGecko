# PyInstaller spec: native, self-contained macOS app, no external interpreter.
import os
from pathlib import Path

root = Path(SPECPATH)
version = os.environ['MOCHI_BUILD_VERSION']
arch = os.environ['MOCHI_TARGET_ARCH']
identity = os.environ.get('MOCHI_CODESIGN_IDENTITY') or None

a = Analysis(
    [str(root / 'launcher.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / 'mochi' / 'assets'), 'mochi/assets'),
           (os.environ['MOCHI_BUILD_NOTICES'], 'licenses')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='MochiGecko',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=arch,
    codesign_identity=identity,
    entitlements_file=None,
)
coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False,
    upx=False,
    name='MochiGecko',
)
app = BUNDLE(
    coll,
    name='MochiGecko.app',
    icon=os.environ['MOCHI_BUILD_ICON'],
    bundle_identifier='com.mochigecko.desktop',
    version=version,
    info_plist={
        'CFBundleName': 'MochiGecko',
        'CFBundleDisplayName': 'Mochi Gecko',
        'NSHumanReadableCopyright': 'Copyright (c) 2026 Nora',
        'CFBundleVersion': version,
        'LSMinimumSystemVersion': '13.0',
        'LSUIElement': True,
        'NSHighResolutionCapable': True,
    },
)
