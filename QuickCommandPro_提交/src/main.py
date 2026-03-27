# -*- coding: utf-8 -*-
"""
QuickCommand Pro - 智能命令助手
程序入口（GUI模式）

功能：解析自然语言命令并执行对应系统操作
版本：1.0.0
"""

import os
import sys
import threading
import time

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, BASE_DIR)

from parser import get_parser
from executor import get_executor
from gui import create_gui
from app_scanner import create_app_scanner
from config_manager import ConfigManager
from common import initialize_app


def main():
    """主函数"""
    config_path = os.path.join(BASE_DIR, 'config.json')
    
    initialize_app(config_path, full_scan=True)
    
    config_manager = ConfigManager(config_path)

    try:
        print("正在初始化解析器...")
        parser = get_parser(config_path)
        print("正在初始化执行器...")
        executor = get_executor(config_path)
        
        print("正在创建GUI...")
        app = create_gui(config_path)
        print("GUI创建成功!")
        
        app.executor = executor
        
        def on_command(command: str) -> dict:
            parsed = parser.parse(command)
            if hasattr(parsed, '__dict__'):
                parsed = parsed.__dict__
            return executor.execute(parsed)
        
        app.on_command_execute = on_command
        
        def scan_apps():
            app.root.after(0, lambda: app.show_scanning_window("正在扫描应用，请稍候..."))
            
            try:
                scanner = create_app_scanner(config_path)
                auto_apps = scanner.scan_all(full_scan=False)
                if auto_apps:
                    config_manager.add_auto_apps(auto_apps)
                    time.sleep(0.5)
                print(f"扫描完成，共找到 {len(auto_apps)} 个应用")
            except Exception as e:
                print(f"扫描应用时发生错误: {e}")
            finally:
                app.root.after(0, lambda: app.hide_scanning_window())
        
        scan_thread = threading.Thread(target=scan_apps, daemon=True)
        scan_thread.start()
        
        print("正在启动GUI主循环...")
        app.run()

    except KeyboardInterrupt:
        print("\n程序已退出")
    except Exception as e:
        print(f"程序异常: {e}")
        import traceback
        traceback.print_exc()
        input("按任意键退出...")


if __name__ == '__main__':
    main()
