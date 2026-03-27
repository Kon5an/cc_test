#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
命令解析器测试脚本
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from quickcommand_pro.parser import SmartCommandParser, parse_command
from quickcommand_pro.app_scanner import AppScanner

def create_test_config():
    """创建测试配置文件"""
    import tempfile
    import json

    config = {
        "auto_apps": {
            "微信": "C:\\Program Files\\WeChat\\WeChat.exe",
            "夸克网盘": "D:\\Software\\System_Util\\Quark\\quark.exe",
            "Steam": "D:\\Games\\Steam\\steam.exe",
            "PyCharm": "D:\\Software\\Dev_Core\\PyCharm 2025.3.3\\bin\\pycharm64.exe"
        },
        "learned_apps": {
            "myapp": "C:\\MyApp\\app.exe"
        },
        "apps": {
            "notepad": {"name": "记事本", "path": "notepad.exe"},
            "calculator": {"name": "计算器", "path": "calc.exe"},
            "chrome": {"name": "谷歌浏览器", "path": "chrome.exe"}
        }
    }

    fd, path = tempfile.mkstemp(suffix='.json', text=True)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    return path

def test_parser():
    """测试解析器"""
    config_path = create_test_config()

    try:
        parser = SmartCommandParser(config_path)

        test_cases = [
            # 基础命令测试
            ("打开浏览器", "open", "browser"),
            ("启动微信", "launch", "微信"),
            ("运行Steam", "launch", "Steam"),
            ("打开D盘", "open", "D"),
            ("打开桌面", "open", "desktop"),

            # 创建命令测试
            ("创建文件夹 test", "mkdir", "test"),
            ("新建文件夹 myfolder", "mkdir", "myfolder"),
            ("创建文件 test.txt", "touch", "test.txt"),

            # 删除命令测试
            ("删除文件 test.txt", "delete", "test.txt"),
            ("删除文件夹 test", "delete", "test"),

            # 系统命令测试
            ("关机", "system", "shutdown"),
            ("重启电脑", "system", "restart"),
            ("锁定屏幕", "system", "lock"),
            ("注销", "system", "logout"),

            # 帮助命令测试
            ("帮助", "help", "show"),
            ("help", "help", "show"),
            ("?", "help", "show"),

            # 清空命令测试
            ("清空日志", "clear", "log"),
            ("clear", "clear", "log"),

            # 同义词测试
            ("启动记事本", "launch", "记事本"),
            ("运行计算器", "launch", "计算器"),
            ("开启PyCharm", "launch", "PyCharm"),
            ("执行notepad", "launch", "notepad"),

            # 模糊匹配测试
            ("打开夸克", "launch", "夸克网盘"),
            ("启动网", "launch", "夸克网盘"),
            ("运行微", "launch", "微信"),

            # 错误命令测试
            ("这是一个无效的命令", None, None),
            ("", None, None),
        ]

        print("=" * 80)
        print("命令解析器测试")
        print("=" * 80)

        passed = 0
        failed = 0

        for test_input, expected_action, expected_target in test_cases:
            result = parser.parse(test_input)

            # 检查解析结果
            success = True
            errors = []

            if expected_action is None:
                # 期望解析失败
                if result.success:
                    success = False
                    errors.append(f"期望解析失败，但解析成功: action={result.action}")
            else:
                # 期望解析成功
                if not result.success:
                    success = False
                    errors.append(f"期望解析成功，但解析失败: error={result.error}")
                else:
                    # 检查action
                    if result.action != expected_action:
                        success = False
                        errors.append(f"action不匹配: 期望={expected_action}, 实际={result.action}")

                    # 检查target是否包含期望值
                    if expected_target and expected_target not in result.target:
                        # 特殊处理模糊匹配
                        if expected_target not in result.params.get('target', ''):
                            success = False
                            errors.append(f"target不匹配: 期望包含={expected_target}, 实际={result.target}")

            if success:
                passed += 1
                print(f"[✓] {test_input:<20} -> action={result.action:<8} target={result.target:<15} confidence={result.confidence:.2f}")
            else:
                failed += 1
                print(f"[✗] {test_input:<20}")
                for error in errors:
                    print(f"    {error}")

        print("\n" + "=" * 80)
        print(f"测试结果: {passed}/{passed + failed} 通过")
        print("=" * 80)

        return failed == 0

    finally:
        # 清理测试文件
        if os.path.exists(config_path):
            os.remove(config_path)

if __name__ == "__main__":
    success = test_parser()
    sys.exit(0 if success else 1)