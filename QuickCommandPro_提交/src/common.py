# -*- coding: utf-8 -*-
"""
公共模块 - 提取main.py和cli.py的公共函数
"""

import os
import sys
import subprocess
import time
from typing import Optional

from parser import get_parser
from executor import get_executor
from app_scanner import create_app_scanner
from config_manager import ConfigManager


def get_base_dir() -> str:
    """
    获取运行路径（兼容exe打包）
    
    Returns:
        基础目录路径
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))


def initialize_app(config_path: str, full_scan: bool = False) -> bool:
    """
    初始化应用程序（首次运行时创建配置并扫描应用）
    
    Args:
        config_path: 配置文件路径
        full_scan: 是否进行全范围扫描
        
    Returns:
        是否为首次运行
    """
    if os.path.exists(config_path):
        return False
        
    print("=" * 50)
    print("首次运行，正在进行初始化...")
    print("=" * 50)
    
    ConfigManager.ensure_config_exists(config_path)
    
    print("正在扫描已安装应用...")
    scanner = create_app_scanner(config_path)
    auto_apps = scanner.scan_all(full_scan=True)
    
    if auto_apps:
        config_manager = ConfigManager(config_path)
        config_manager.add_auto_apps(auto_apps)
        print(f"扫描完成，共找到 {len(auto_apps)} 个应用")
    
    print("初始化完成！")
    print("=" * 50)
    
    return True


def scan_and_update_apps(config_path: str, full_scan: bool = False) -> int:
    """
    扫描并更新应用列表
    
    Args:
        config_path: 配置文件路径
        full_scan: 是否进行全范围扫描
        
    Returns:
        找到的应用数量
    """
    print("正在扫描已安装应用...")
    scanner = create_app_scanner(config_path)
    auto_apps = scanner.scan_all(full_scan=full_scan)
    
    if auto_apps:
        config_manager = ConfigManager(config_path)
        config_manager.add_auto_apps(auto_apps)
        time.sleep(0.5)
        print("应用数据保存完成!")
    
    print(f"扫描完成，共找到 {len(auto_apps)} 个应用")
    return len(auto_apps)


def run_command_line(config_path: str):
    """
    运行命令行交互模式
    
    Args:
        config_path: 配置文件路径
    """
    parser = get_parser(config_path)
    executor = get_executor(config_path)

    print("=" * 50)
    print("QuickCommand Pro - 智能命令助手 (命令行模式)")
    print("=" * 50)
    print("提示: 输入 '帮助' 查看可用命令")
    print("提示: 输入 'exit' 退出程序")
    print("-" * 50)

    try:
        while True:
            command = input("请输入命令: ").strip()
            if not command:
                continue
            if command.lower() == 'exit':
                print("程序已退出")
                break
            parsed = parser.parse(command)
            if hasattr(parsed, '__dict__'):
                parsed = parsed.__dict__
            result = executor.execute(parsed)
            if result.get('success'):
                print(f"[成功] {result.get('message', '命令执行成功')}")
            else:
                print(f"[失败] {result.get('message', '命令执行失败')}")
            print("-" * 50)
    except KeyboardInterrupt:
        print("\n程序已退出")
    except Exception as e:
        print(f"程序异常: {e}")
        import traceback
        traceback.print_exc()
