# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import shutil

project_root = Path(SPECPATH)
opening_source = project_root / 'opening_presets.json'
if not opening_source.is_file():
    raise FileNotFoundError(opening_source)
a = Analysis(
    ['run_chessbot.py'],
    pathex=[],
    binaries=[('C:\\stockfish\\stockfish.exe', '.')],
    datas=[('target_player_styles', 'target_player_styles')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ChessBot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# Keep user-edited opening lists when rebuilding into an existing distribution.
opening_destination = Path(DISTPATH) / 'opening_presets.json'
if not opening_destination.exists():
    shutil.copy2(opening_source, opening_destination)
