# -*- mode: python ; coding: utf-8 -*-
import sys as _sys

_win = _sys.platform == 'win32'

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
    name='Prompt-Live',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon='logo/prompt-live.ico' if _win else 'logo/prompt-live.icns',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='Prompt-Live',
)

if not _win:
    app = BUNDLE(
        coll,
        name='Prompt-Live.app',
        icon='logo/prompt-live.icns',
        bundle_identifier='com.promptlive.app',
        info_plist={
            'NSHighResolutionCapable': True,
            'CFBundleShortVersionString': '1.1.0',
            'LSMinimumSystemVersion': '11.0',
        },
    )
