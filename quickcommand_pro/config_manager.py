# -*- coding: utf-8 -*-
"""
配置管理模块 - 统一配置文件管理
"""

import os
import json
import threading
import tempfile
import shutil
from typing import Dict, Optional
from pathlib import Path


class ConfigManager:
    """配置管理器"""

    DEFAULT_CONFIG = {
        'settings': {
            'window_width': 600,
            'window_height': 450,
            'font_family': 'Microsoft YaHei',
            'font_fallback': ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'Segoe UI'],
            'font_size': 10,
            'log_max_lines': 100,
            'default_browser_url': 'https://www.baidu.com'
        },
        'apps': {
            'notepad': {'name': '记事本', 'path': 'notepad.exe'},
            'calculator': {'name': '计算器', 'path': 'calc.exe'},
            'cmd': {'name': '命令提示符', 'path': 'cmd.exe'},
            'explorer': {'name': '文件资源管理器', 'path': 'explorer.exe'},
            'clock': {'name': '时钟', 'path': 'timedate.cpl'},
            'control': {'name': '控制面板', 'path': 'control.exe'},
            'devmgmt': {'name': '设备管理器', 'path': 'devmgmt.msc'},
            'diskmgmt': {'name': '磁盘管理', 'path': 'diskmgmt.msc'},
            'taskmgr': {'name': '任务管理器', 'path': 'taskmgr.exe'},
            'regedit': {'name': '注册表编辑器', 'path': 'regedit.exe'},
            'msconfig': {'name': '系统配置', 'path': 'msconfig.exe'},
            'mspaint': {'name': '画图', 'path': 'mspaint.exe'},
            'wordpad': {'name': '写字板', 'path': 'wordpad.exe'},
            'magnify': {'name': '放大镜', 'path': 'magnify.exe'},
            'osk': {'name': '屏幕键盘', 'path': 'osk.exe'},
            'mstsc': {'name': '远程桌面连接', 'path': 'mstsc.exe'},
            'eventvwr': {'name': '事件查看器', 'path': 'eventvwr.msc'},
            'services': {'name': '服务', 'path': 'services.msc'},
            'secpol': {'name': '本地安全策略', 'path': 'secpol.msc'},
            'compmgmt': {'name': '计算机管理', 'path': 'compmgmt.msc'}
        },
        'auto_apps': {},
        'learned_apps': {}
    }

    def __init__(self, config_path: str = None):
        """
        初始化配置管理器

        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config = self._load_config()

    def _load_config(self) -> Dict:
        """加载配置文件"""
        if not self.config_path or not os.path.exists(self.config_path):
            return self.DEFAULT_CONFIG.copy()

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # 合并默认配置，确保所有键都存在
                merged_config = self.DEFAULT_CONFIG.copy()
                merged_config.update(config)
                return merged_config
        except json.JSONDecodeError as e:
            print(f"配置文件解析失败: {e}")
            return self.DEFAULT_CONFIG.copy()
        except Exception as e:
            print(f"加载配置失败: {e}")
            return self.DEFAULT_CONFIG.copy()

    def save_config(self) -> bool:
        """
        保存配置到文件（原子写入）

        Returns:
            是否成功
        """
        if not self.config_path:
            return False

        try:
            config_dir = os.path.dirname(self.config_path)
            os.makedirs(config_dir, exist_ok=True)
            
            temp_fd, temp_path = tempfile.mkstemp(
                suffix='.json',
                dir=config_dir,
                prefix='.tmp_config_'
            )
            
            try:
                with os.fdopen(temp_fd, 'w', encoding='utf-8') as f:
                    json.dump(self.config, f, ensure_ascii=False, indent=4)
                
                shutil.move(temp_path, self.config_path)
                return True
            except Exception:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                raise
                
        except PermissionError:
            print(f"权限不足，无法保存配置: {self.config_path}")
            return False
        except OSError as e:
            print(f"保存配置失败: {e}")
            return False
        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def get(self, key: str, default=None):
        """获取配置值"""
        return self.config.get(key, default)

    def set(self, key: str, value):
        """设置配置值"""
        self.config[key] = value

    def get_all_apps(self) -> Dict[str, str]:
        """获取所有应用（包括auto_apps、learned_apps和apps）"""
        apps = {}
        
        # 添加自动扫描的应用
        auto_apps = self.config.get('auto_apps', {})
        apps.update(auto_apps)
        
        # 添加学习的应用
        learned_apps = self.config.get('learned_apps', {})
        apps.update(learned_apps)
        
        # 添加内置应用
        apps_config = self.config.get('apps', {})
        for app_key, app_info in apps_config.items():
            if isinstance(app_info, dict):
                apps[app_key] = app_info.get('path', '')
            else:
                apps[app_key] = str(app_info)
        
        return apps

    def add_learned_app(self, app_name: str, app_path: str) -> bool:
        """
        添加学习的应用

        Args:
            app_name: 应用名称
            app_path: 应用路径

        Returns:
            是否成功
        """
        if not app_name or not app_path:
            return False

        # 确保 learned_apps 存在
        if 'learned_apps' not in self.config:
            self.config['learned_apps'] = {}

        # 保存到内存配置
        self.config['learned_apps'][app_name.lower().strip()] = app_path.strip()
        
        # 写入配置文件
        return self.save_config()

    def add_auto_apps(self, apps: Dict[str, str]) -> bool:
        """
        添加自动扫描的应用

        Args:
            apps: 应用映射字典

        Returns:
            是否成功
        """
        if not apps:
            return False

        # 确保 auto_apps 存在
        if 'auto_apps' not in self.config:
            self.config['auto_apps'] = {}

        # 更新自动扫描的应用
        self.config['auto_apps'].update(apps)
        
        # 写入配置文件
        return self.save_config()

    @staticmethod
    def ensure_config_exists(config_path: str) -> bool:
        """
        确保配置文件存在，如果不存在则创建默认配置

        Args:
            config_path: 配置文件路径

        Returns:
            是否创建了新配置文件
        """
        config_created = False
        if not os.path.exists(config_path):
            print(f"配置文件不存在，正在创建默认配置: {config_path}")
            # 确保目录存在
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            # 创建默认配置文件
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(ConfigManager.DEFAULT_CONFIG, f, ensure_ascii=False, indent=4)
            print("默认配置创建成功!")
            config_created = True
            
            # 添加延迟，确保文件完全写入
            import time
            print("等待配置文件写入...")
            time.sleep(1)
            print("配置文件写入完成!")
        
        return config_created


# 单例实例
_config_instance: Optional[ConfigManager] = None
_config_lock = threading.Lock()


def get_config_manager(config_path: str = None) -> ConfigManager:
    """获取配置管理器单例（线程安全）"""
    global _config_instance
    with _config_lock:
        if _config_instance is None:
            _config_instance = ConfigManager(config_path)
        return _config_instance