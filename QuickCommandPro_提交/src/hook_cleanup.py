# -*- coding: utf-8 -*-
"""
PyInstaller运行时钩子 - 清理旧的临时目录
"""

import sys
import os
import shutil
import tempfile
import glob


def cleanup_old_temp_dirs():
    """清理旧的临时目录（程序启动时调用）"""
    try:
        temp_base = tempfile.gettempdir()
        mei_dirs = glob.glob(os.path.join(temp_base, 'MEI*'))
        
        current_mei = getattr(sys, '_MEIPASS', None)
        
        for mei_dir in mei_dirs:
            try:
                if os.path.isdir(mei_dir):
                    if current_mei and os.path.normpath(mei_dir) == os.path.normpath(current_mei):
                        continue
                    shutil.rmtree(mei_dir, ignore_errors=True)
            except PermissionError:
                pass
            except OSError:
                pass
    except PermissionError:
        pass
    except OSError:
        pass


cleanup_old_temp_dirs()
