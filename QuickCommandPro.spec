# -*- mode: python ; coding: utf-8 -*-
import os
import sys

python_path = sys.prefix
tcl_path = os.path.join(python_path, 'tcl')

a = Analysis(
    ['quickcommand_pro\\main.py'],
    pathex=['quickcommand_pro'],
    binaries=[],
    datas=[
        (os.path.join(tcl_path, 'tcl8.6'), 'tcl'),
        (os.path.join(tcl_path, 'tk8.6'), 'tk'),
    ],
    hiddenimports=['app_scanner', 'parser', 'executor', 'gui', 'config_manager', 'log_manager', 'common'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['quickcommand_pro\\hook_cleanup.py'],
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
    name='QuickCommandPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    onefile=True,
    icon=None,
)
