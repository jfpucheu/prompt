# -*- mode: python ; coding: utf-8 -*-
import os as _os
import re as _re
import sys as _sys

_win = _sys.platform == 'win32'

# Version affichée par macOS (Finder › Lire les informations) : la CI de release
# passe le tag (« v1.5.0 ») ; les builds locaux et de PR restent en 0.0.0.
_tag = _os.environ.get('PROMPTINGLIVE_VERSION', '')
_version = _tag.lstrip('v') if _re.fullmatch(r'v?\d+\.\d+\.\d+', _tag) else '0.0.0'

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('fonts', 'fonts'),
        ('web', 'web'),        # client iPad servi par web_server.py
        ('assets', 'assets'),  # icônes du thème (theme.py)
    ],
    hiddenimports=[
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'PyQt6.QtNetwork',
        'PyQt6.QtPrintSupport',
        'zeroconf',
        'zeroconf._utils.ipaddress',
        'zeroconf._dns',
        'ifaddr',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyMuPDF', 'docx'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PromptingLive',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon='logo/promptinglive.ico' if _win else 'logo/promptinglive.icns',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='PromptingLive',
)

if not _win:
    app = BUNDLE(
        coll,
        name='PromptingLive.app',
        icon='logo/promptinglive.icns',
        bundle_identifier='com.promptlive.app',
        info_plist={
            'NSHighResolutionCapable': True,
            'CFBundleShortVersionString': _version,
            'CFBundleVersion': _version,
            'LSMinimumSystemVersion': '11.0',
        },
    )
