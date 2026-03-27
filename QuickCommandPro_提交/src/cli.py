# -*- coding: utf-8 -*-
"""
QuickCommand Pro - 智能命令助手
命令行模式入口

功能：解析自然语言命令并执行对应系统操作
版本：1.0.0
"""

import os
import sys

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)

from config_manager import ConfigManager
from common import initialize_app, scan_and_update_apps, run_command_line


def main():
    """主函数"""
    config_path = os.path.join(BASE_DIR, 'config.json')
    
    initialize_app(config_path, full_scan=True)
    
    ConfigManager(config_path)
    
    try:
        scan_and_update_apps(config_path, full_scan=False)
        print("-" * 50)
        run_command_line(config_path)
    except KeyboardInterrupt:
        print("\n程序已退出")
    except Exception as e:
        print(f"程序异常: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
