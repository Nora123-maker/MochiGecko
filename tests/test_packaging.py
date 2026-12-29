"""Static distribution checks; real bundle smoke is macOS-only."""
import ast
from pathlib import Path
import re
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Packaging(unittest.TestCase):
    def test_build_script_syntax_and_frozen_launch(self):
        subprocess.run(['bash','-n',str(ROOT/'build_app.command')],check=True)
        script=(ROOT/'build_app.command').read_text()
        self.assertIn('import mochi.app',script)
        self.assertIn('ditto -c -k --sequesterRsrc --keepParent',script)
        self.assertIn('ditto -x -k',script)
        self.assertIn('codesign --verify --deep --strict',script)
        self.assertIn('--bundle-smoke-test',script)
        self.assertIn('PATH=/usr/bin:/bin',script)
        self.assertIn('shasum -a 256',script)
        self.assertNotIn('spctl --master-disable',script)
        self.assertNotIn('xattr -',script)
        ast.parse((ROOT/'launcher.py').read_text())
        ast.parse((ROOT/'MochiGecko.spec').read_text())

    def test_spec_embeds_data_and_target_metadata(self):
        spec=(ROOT/'MochiGecko.spec').read_text()
        for required in ('mochi/assets','console=False','target_arch=arch',
                         "bundle_identifier='com.mochigecko.desktop'",
                         "'LSUIElement': True","'LSMinimumSystemVersion': '13.0'",
                         "'CFBundleVersion': version","version=version"):
            self.assertIn(required,spec)
        version=re.search(r'Mochi 守宫桌宠 v(\d+\.\d+\.\d+)', (ROOT/'mochi/app.py').read_text())
        self.assertIsNotNone(version)
        for path in ('leopard/idle/00.png','fat_tail/idle/00.png','gargoyle/idle/00.png','giant/idle/00.png','crested/idle/00.png'):
            self.assertTrue((ROOT/'mochi/assets'/path).is_file())

    def test_ci_build_is_manual_and_native(self):
        workflow=(ROOT/'.github/workflows/build-macos.yml').read_text()
        for required in ('workflow_dispatch:', 'runner: macos-15\n',
                         'runner: macos-15-intel', 'arch: arm64',
                         'arch: x86_64', 'contents: read',
                         'bash build_app.command', 'actions/upload-artifact@v4'):
            self.assertIn(required,workflow)
        self.assertNotIn('push:',workflow)
        self.assertNotIn('release:',workflow)
        self.assertNotIn('secrets.',workflow)
