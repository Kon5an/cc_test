# -*- coding: utf-8 -*-
"""
命令执行模块 v3.0 - 改进的应用启动逻辑
修复：路径验证、异常处理、智能匹配
"""

import os
import subprocess
import json
import webbrowser
import shutil
import threading
from pathlib import Path
from typing import Dict, Callable, Optional, List
from config_manager import ConfigManager


class CommandExecutor:
    """命令执行器"""

    def __init__(self, config_path: str = None):
        """
        初始化执行器

        Args:
            config_path: 配置文件路径
        """
        self.config_manager = ConfigManager(config_path)
        self.config = self.config_manager.config
        self._setup_handlers()

    def _setup_handlers(self):
        """设置命令处理器映射"""
        self.handlers = {
            'open': self._handle_open,
            'open_path': self._handle_open_path,
            'launch': self._handle_launch,
            'mkdir': self._handle_mkdir,
            'touch': self._handle_touch,
            'delete': self._handle_delete,
            'system': self._handle_system,
            'help': self._handle_help,
            'clear': self._handle_clear,
        }

    def execute(self, parsed_command: Dict) -> Dict:
        """
        执行解析后的命令

        Args:
            parsed_command: 解析后的命令对象

        Returns:
            执行结果字典
        """
        if not parsed_command.get('success', False):
            candidates = parsed_command.get('candidates', [])
            if candidates:
                return {
                    'success': False,
                    'message': f'未找到应用 "{parsed_command.get("target", "")}"',
                    'suggestion': parsed_command.get('suggestion', ''),
                    'candidates': candidates,
                    'need_selection': True,
                    'hint': self._format_candidates_hint(candidates)
                }
            return {
                'success': False,
                'message': parsed_command.get('error', '无效的命令'),
                'suggestion': parsed_command.get('suggestion', '')
            }

        if parsed_command.get('need_selection', False):
            candidates = parsed_command.get('candidates', [])
            if candidates:
                return {
                    'success': False,
                    'message': f'找到多个匹配项，请选择:',
                    'candidates': candidates,
                    'need_selection': True,
                    'hint': self._format_candidates_hint(candidates)
                }

        action = parsed_command.get('action')
        handler = self.handlers.get(action)

        if handler:
            try:
                return handler(parsed_command)
            except Exception as e:
                return {
                    'success': False,
                    'message': f'执行失败: {str(e)}',
                    'error_detail': str(e)
                }
        else:
            return {
                'success': False,
                'message': f'未知的操作类型: {action}'
            }

    def _format_candidates_hint(self, candidates: List) -> str:
        """格式化候选提示"""
        if not candidates:
            return ''
        lines = ['您是否想要打开以下应用？']
        for i, cand in enumerate(candidates, 1):
            lines.append(f"  {i}. {cand['name']}")
        return '\n'.join(lines)

    def execute_selection(self, selected_candidate: Dict) -> Dict:
        """
        执行用户选择的候选应用

        Args:
            selected_candidate: 用户选择的候选 {'name': ..., 'path': ...}

        Returns:
            执行结果
        """
        app_name = selected_candidate.get('name', '')
        app_path = selected_candidate.get('path', '')
        
        if not app_path:
            return {'success': False, 'message': f'应用路径无效: {app_name}'}
        
        return self._validate_and_launch(app_path, app_name)

    def _handle_open(self, cmd: Dict) -> Dict:
        """处理打开命令"""
        target_type = cmd.get('target_type', '')
        target = cmd.get('target', '')
        
        default_url = self.config.get('settings', {}).get('default_browser_url', 'https://www.baidu.com')

        if target_type == 'browser':
            try:
                webbrowser.open(default_url)
                return {'success': True, 'message': '已打开默认浏览器'}
            except Exception as e:
                return {'success': False, 'message': f'打开浏览器失败: {str(e)}'}

        if target_type in ['chrome', 'edge', 'firefox']:
            apps_dict = self.config.get('apps', {})
            app_config = apps_dict.get(target_type, {})

            if isinstance(app_config, dict):
                path = app_config.get('path', '')
                display_name = app_config.get('name', target_type)
            elif isinstance(app_config, str):
                path = app_config
                display_name = target_type
            else:
                webbrowser.open(default_url)
                return {'success': True, 'message': f'浏览器配置错误，已打开默认浏览器'}

            if path:
                if self._validate_and_launch(path, display_name):
                    return {'success': True, 'message': f'已启动 {display_name}'}
            else:
                webbrowser.open(default_url)
                return {'success': True, 'message': f'{display_name} 路径未配置，已打开默认浏览器'}

        if target_type == 'drive':
            return self._open_drive(target)

        # 打开系统文件夹
        if target_type in ['desktop', 'documents', 'downloads', 'pictures', 'music', 'videos']:
            return self._open_system_folder(target_type)

        return {'success': False, 'message': f'无法打开: {target}'}

    def _open_drive(self, drive: str) -> Dict:
        """打开磁盘驱动器"""
        try:
            # 处理驱动器格式
            drive_letter = drive.upper().replace(':', '')
            if not drive_letter or len(drive_letter) != 1:
                return {'success': False, 'message': f'无效的驱动器: {drive}'}

            drive_path = f'{drive_letter}:\\'

            if not os.path.exists(drive_path):
                return {'success': False, 'message': f'驱动器 {drive_path} 不存在'}

            os.startfile(drive_path)
            return {'success': True, 'message': f'已打开 {drive_path}'}

        except Exception as e:
            return {'success': False, 'message': f'打开驱动器失败: {str(e)}'}

    def _open_system_folder(self, folder_type: str) -> Dict:
        """打开系统文件夹"""
        folder_mapping = {
            'desktop': 'Desktop',
            'documents': 'Documents',
            'downloads': 'Downloads',
            'pictures': 'Pictures',
            'music': 'Music',
            'videos': 'Videos',
        }

        if folder_type not in folder_mapping:
            return {'success': False, 'message': f'未知的文件夹类型: {folder_type}'}

        folder_name = folder_mapping[folder_type]
        folder_path = self._get_special_folder(folder_name)

        if not folder_path or not os.path.exists(folder_path):
            return {'success': False, 'message': f'无法找到 {folder_type} 文件夹'}

        try:
            os.startfile(folder_path)
            return {'success': True, 'message': f'已打开 {folder_path}'}
        except Exception as e:
            return {'success': False, 'message': f'打开文件夹失败: {str(e)}'}

    def _handle_open_path(self, cmd: Dict) -> Dict:
        """处理打开自定义路径命令"""
        target = cmd.get('params', {}).get('target', '')
        target = target.strip()

        if not target:
            return {'success': False, 'message': '请指定路径'}

        # 处理路径格式
        if target.startswith('~'):
            # 展开波浪号
            target = os.path.expanduser(target)

        if not os.path.isabs(target):
            target = os.path.abspath(target)

        if not os.path.exists(target):
            return {'success': False, 'message': f'路径不存在: {target}'}

        try:
            os.startfile(target)
            return {'success': True, 'message': f'已打开: {target}'}
        except Exception as e:
            return {'success': False, 'message': f'打开路径失败: {str(e)}'}

    def _handle_launch(self, cmd: Dict) -> Dict:
        """处理启动应用命令 - 核心改进"""
        target = cmd.get('target', '').strip()
        target_lower = target.lower()

        if not target:
            return {'success': False, 'message': '请指定要启动的应用'}

        # 优先级1：从learned_apps查找（用户学习的应用，优先级最高）
        learned_apps = self.config.get('learned_apps', {})
        if target_lower in learned_apps:
            app_path = learned_apps[target_lower]
            return self._validate_and_launch(app_path, target)

        # 优先级2：从auto_apps查找（自动扫描的应用）
        auto_apps = self.config.get('auto_apps', {})
        for app_name, app_path in auto_apps.items():
            # 完全匹配（包括反斜杠替换）
            app_name_normalized = app_name.replace('\\', '').replace('/', '').lower()
            target_normalized = target.replace('\\', '').replace('/', '').lower()

            if app_name_normalized == target_normalized:
                return self._validate_and_launch(app_path, target)

        # 取消模糊匹配功能，只保留完全匹配
        # 这样输入"warframe"就不会匹配到"WeGame"

        # 优先级4：从内置apps查找（仅用于系统内置命令）
        apps = self.config.get('apps', {})
        app_config = apps.get(target_lower)

        # 处理常见应用的别名
        app_aliases = {
            '记事本': 'notepad',
            '计算器': 'calculator',
            '命令提示符': 'cmd',
            '文件资源管理器': 'explorer',
            '资源管理器': 'explorer',
            '时钟': 'clock',
            '控制面板': 'control',
            '设备管理器': 'devmgmt',
            '磁盘管理': 'diskmgmt',
            '任务管理器': 'taskmgr',
            '注册表编辑器': 'regedit',
            '系统配置': 'msconfig',
            '画图': 'mspaint',
            '写字板': 'wordpad',
            '放大镜': 'magnify',
            '屏幕键盘': 'osk',
            '远程桌面连接': 'mstsc',
            '事件查看器': 'eventvwr',
            '服务': 'services',
            '本地安全策略': 'secpol',
            '计算机管理': 'compmgmt'
        }

        # 如果直接匹配失败，尝试使用别名
        if not app_config:
            alias = app_aliases.get(target)
            if alias:
                app_config = apps.get(alias)

        if app_config:
            if isinstance(app_config, dict):
                app_path = app_config.get('path', '')
                if app_path:
                    return self._validate_and_launch(app_path, app_config.get('name', target))
            else:
                return self._validate_and_launch(str(app_config), target)

        # 优先级5：尝试直接执行（系统命令）
        return self._try_direct_launch(target)

    def _validate_and_launch(self, app_path: str, app_name: str) -> Dict:
        """
        验证路径并启动应用

        Args:
            app_path: 应用路径（可以是字符串或dict）
            app_name: 应用名称

        Returns:
            执行结果
        """
        # 处理app_path可能是dict的情况
        if isinstance(app_path, dict):
            app_path = app_path.get('path', '')
            if not app_path:
                return {'success': False, 'message': f'应用路径无效: {app_name}'}

        # 清理路径
        app_path = self._clean_app_path(app_path)

        # 特殊处理系统文件
        if app_path.endswith(('.cpl', '.msc')):
            return self._launch_system_file(app_path, app_name)

        # 检查文件是否存在
        if not os.path.exists(app_path):
            return self._handle_missing_path(app_path, app_name)

        # 检查是否是卸载程序
        if self._is_uninstaller(app_path):
            return self._handle_uninstaller(app_path, app_name)

        # 检查是否是可执行文件
        if not app_path.endswith('.exe') and not os.path.isdir(app_path):
            return self._handle_non_exe_file(app_path, app_name)

        # 启动应用
        return self._launch_exe(app_path, app_name)

    def _clean_app_path(self, app_path: str) -> str:
        """
        清理应用路径

        Args:
            app_path: 原始路径

        Returns:
            清理后的路径
        """
        app_path = str(app_path).strip()

        # 处理引号
        if app_path.startswith('"') and app_path.endswith('"'):
            app_path = app_path[1:-1]

        return app_path

    def _launch_system_file(self, app_path: str, app_name: str) -> Dict:
        """
        启动系统文件（.cpl 或 .msc）

        Args:
            app_path: 文件路径
            app_name: 应用名称

        Returns:
            执行结果
        """
        try:
            if app_path.endswith('.cpl'):
                try:
                    subprocess.Popen([app_path], shell=True)
                except (FileNotFoundError, OSError):
                    subprocess.Popen(['control', app_path], shell=True)
            else:
                subprocess.Popen([app_path], shell=True)
            return {'success': True, 'message': f'已启动: {app_name}'}
        except Exception as e:
            return {
                'success': False,
                'message': f'启动失败: {str(e)}',
                'error_detail': str(e)
            }

    def _handle_missing_path(self, app_path: str, app_name: str) -> Dict:
        """
        处理路径不存在的情况

        Args:
            app_path: 文件路径
            app_name: 应用名称

        Returns:
            执行结果
        """
        try:
            if shutil.which(app_path):
                return self._launch_exe(app_path, app_name)
            else:
                return {
                    'success': False,
                    'need_learn': True,
                    'app_name': app_name,
                    'message': f'应用路径不存在: {app_path}',
                    'suggestion': f'请输入 {app_name} 的新程序路径以更新此命令'
                }
        except Exception:
            return {
                'success': False,
                'need_learn': True,
                'app_name': app_name,
                'message': f'应用路径不存在: {app_path}',
                'suggestion': f'请输入 {app_name} 的新程序路径以更新此命令'
            }

    def _is_uninstaller(self, app_path: str) -> bool:
        """
        检查是否是卸载程序

        Args:
            app_path: 文件路径

        Returns:
            是否是卸载程序
        """
        path_lower = app_path.lower()
        return any(keyword in path_lower for keyword in ['unins', 'maintenance', 'uninstall'])

    def _handle_uninstaller(self, app_path: str, app_name: str) -> Dict:
        """
        处理卸载程序的情况

        Args:
            app_path: 文件路径
            app_name: 应用名称

        Returns:
            执行结果
        """
        app_dir = os.path.dirname(app_path)
        main_exe = self._find_main_exe(app_dir)
        if main_exe:
            return self._launch_exe(main_exe, app_name)
        else:
            return {
                'success': False,
                'message': f'找到的是卸载程序，无法启动: {app_name}',
                'suggestion': f'请重新配置 {app_name} 的路径'
            }

    def _handle_non_exe_file(self, app_path: str, app_name: str) -> Dict:
        """
        处理非exe文件的情况

        Args:
            app_path: 文件路径
            app_name: 应用名称

        Returns:
            执行结果
        """
        try:
            subprocess.Popen([app_path], shell=True)
            return {'success': True, 'message': f'已启动: {app_name}'}
        except Exception:
            main_exe = self._find_main_exe(app_path)
            if main_exe:
                return self._launch_exe(main_exe, app_name)
            return {
                'success': False,
                'message': f'无法启动文件: {app_path}'
            }

    def _find_main_exe(self, directory: str) -> Optional[str]:
        """
        在目录中查找主程序exe

        Args:
            directory: 目录路径

        Returns:
            主程序路径或 None
        """
        common_exe_names = [
            app_name for app_name in [
                'app.exe', 'main.exe', 'launcher.exe', 'start.exe',
                f'{os.path.basename(directory).rstrip(".app")}.exe'
            ] if os.path.exists(os.path.join(directory, app_name))
        ]

        if common_exe_names:
            return os.path.join(directory, common_exe_names[0])

        # 查找目录中的第一个exe文件
        try:
            for item in os.listdir(directory):
                item_path = os.path.join(directory, item)
                if os.path.isfile(item_path) and item_path.endswith('.exe'):
                    return item_path

            # 检查子目录
            for subdir in os.listdir(directory):
                subdir_path = os.path.join(directory, subdir)
                if os.path.isdir(subdir_path):
                    for item in os.listdir(subdir_path):
                        item_path = os.path.join(subdir_path, item)
                        if os.path.isfile(item_path) and item_path.endswith('.exe'):
                            return item_path
        except Exception:
            pass

        return None

    def _launch_exe(self, exe_path: str, app_name: str) -> Dict:
        """
        启动exe文件

        Args:
            exe_path: exe文件路径
            app_name: 应用名称

        Returns:
            执行结果
        """
        try:
            # 使用 Popen 启动，不等待完成
            subprocess.Popen([exe_path], shell=True)
            return {'success': True, 'message': f'已启动: {app_name}'}
        except PermissionError as e:
            return {
                'success': False,
                'message': f'权限不足，无法启动: {str(e)}'
            }
        except FileNotFoundError:
            return {
                'success': False,
                'message': f'找不到文件: {exe_path}'
            }
        except Exception as e:
            return {
                'success': False,
                'message': f'启动失败: {str(e)}',
                'error_detail': str(e)
            }

    def _try_direct_launch(self, app_name: str) -> Dict:
        """
        尝试直接执行（系统命令）

        Args:
            app_name: 应用名称

        Returns:
            执行结果
        """
        try:
            # 先检查命令是否存在于系统路径中
            if shutil.which(app_name):
                # 命令存在，执行
                subprocess.Popen([app_name], shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                return {'success': True, 'message': f'已启动: {app_name}'}
            else:
                # 命令不存在，需要学习
                return {
                    'success': False,
                    'need_learn': True,
                    'app_name': app_name,
                    'message': f'未找到应用: {app_name}',
                    'suggestion': f'请输入 {app_name} 的程序路径以学习此命令'
                }
        except FileNotFoundError:
            return {
                'success': False,
                'need_learn': True,
                'app_name': app_name,
                'message': f'未找到应用: {app_name}',
                'suggestion': f'请输入 {app_name} 的程序路径以学习此命令'
            }
        except Exception as e:
            return {
                'success': False,
                'message': f'启动失败: {str(e)}',
                'error_detail': str(e)
            }

    def _handle_mkdir(self, cmd: Dict) -> Dict:
        """处理创建文件夹命令"""
        folder_name = cmd.get('params', {}).get('target', '')

        if not folder_name:
            return {'success': False, 'message': '请指定文件夹名称'}

        folder_name = folder_name.strip()

        # 清理非法字符
        invalid_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
        for char in invalid_chars:
            folder_name = folder_name.replace(char, '')

        if not folder_name:
            return {'success': False, 'message': '文件夹名称包含非法字符'}

        # 在当前工作目录创建
        target_path = os.path.join(os.getcwd(), folder_name)

        try:
            os.makedirs(target_path, exist_ok=True)
            if os.path.exists(target_path):
                return {'success': True, 'message': f'已创建文件夹: {target_path}'}
            else:
                return {'success': False, 'message': f'创建失败: 未知错误'}
        except FileExistsError:
            return {'success': False, 'message': f'文件夹已存在: {folder_name}'}
        except PermissionError:
            return {'success': False, 'message': f'权限不足，无法创建文件夹'}
        except Exception as e:
            return {'success': False, 'message': f'创建失败: {str(e)}'}

    def _handle_touch(self, cmd: Dict) -> Dict:
        """处理创建文件命令"""
        file_name = cmd.get('params', {}).get('target', '')

        if not file_name:
            return {'success': False, 'message': '请指定文件名称'}

        file_name = file_name.strip()

        target_path = os.path.join(os.getcwd(), file_name)

        try:
            Path(target_path).touch(exist_ok=True)
            return {'success': True, 'message': f'已创建文件: {target_path}'}
        except FileExistsError:
            return {'success': False, 'message': f'文件已存在: {file_name}'}
        except Exception as e:
            return {'success': False, 'message': f'创建失败: {str(e)}'}

    def _handle_delete(self, cmd: Dict) -> Dict:
        """处理删除命令"""
        target = cmd.get('params', {}).get('target', '')
        target_type = cmd.get('target_type', '')

        if not target:
            return {'success': False, 'message': '请指定要删除的目标'}

        target = target.strip()

        # 转换为绝对路径
        if not os.path.isabs(target):
            target_path = os.path.join(os.getcwd(), target)
        else:
            target_path = target

        if not os.path.exists(target_path):
            return {'success': False, 'message': f'目标不存在: {target}'}

        try:
            if target_type == 'folder' or os.path.isdir(target_path):
                shutil.rmtree(target_path)
                return {'success': True, 'message': f'已删除文件夹: {target_path}'}
            else:
                os.remove(target_path)
                return {'success': True, 'message': f'已删除文件: {target_path}'}
        except PermissionError:
            return {'success': False, 'message': f'权限不足，无法删除'}
        except Exception as e:
            return {'success': False, 'message': f'删除失败: {str(e)}'}

    def _handle_system(self, cmd: Dict) -> Dict:
        """处理系统操作命令"""
        target_type = cmd.get('target_type', '')

        system_commands = {
            'shutdown': ('shutdown', '/s', '/t', '0'),
            'restart': ('shutdown', '/r', '/t', '0'),
            'logout': ('shutdown', '/l'),
            'lock': ('rundll32.exe', 'user32.dll,LockWorkStation'),
        }

        if target_type not in system_commands:
            return {'success': False, 'message': f'未知的系统操作: {target_type}'}

        try:
            command_args = system_commands[target_type]
            subprocess.run(command_args, shell=True, check=False)

            action_names = {
                'shutdown': '关机',
                'restart': '重启',
                'logout': '注销',
                'lock': '锁定',
            }
            return {'success': True, 'message': f'正在执行: {action_names.get(target_type, target_type)}'}
        except Exception as e:
            return {'success': False, 'message': f'执行失败: {str(e)}'}

    def _handle_help(self, cmd: Dict) -> Dict:
        """处理帮助命令"""
        from parser import get_parser
        help_text = get_parser().get_help_text()
        return {'success': True, 'message': help_text}

    def _handle_clear(self, cmd: Dict) -> Dict:
        """处理清空日志命令"""
        return {'success': True, 'message': '__CLEAR_LOG__', 'clear_log': True}

    def save_learned_app(self, app_name: str, app_path: str) -> Dict:
        """
        保存学习到的应用

        Args:
            app_name: 应用名称
            app_path: 应用路径

        Returns:
            结果字典
        """
        if not app_name or not app_path:
            return {'success': False, 'message': '应用名称和路径不能为空'}

        # 使用配置管理器保存
        success = self.config_manager.add_learned_app(app_name, app_path)
        if success:
            return {'success': True, 'message': f'已学习: {app_name} -> {app_path}'}
        else:
            return {'success': False, 'message': '保存学习应用失败'}

    def _get_special_folder(self, folder_name: str) -> Optional[str]:
        """
        获取系统特殊文件夹路径

        Args:
            folder_name: 文件夹名称 (Desktop, Documents, Downloads, etc.)

        Returns:
            文件夹路径或 None
        """
        try:
            import ctypes
            from ctypes import wintypes

            # Windows 特殊文件夹 CSIDL
            csidl_map = {
                'Desktop': 0,
                'Documents': 5,
                'Downloads': 40,
                'Pictures': 39,
                'Music': 13,
                'Videos': 14,
            }

            if folder_name in csidl_map:
                csidl = csidl_map[folder_name]
                buffer = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
                ctypes.windll.shell32.SHGetFolderPathW(0, csidl, 0, 0, buffer)
                return buffer.value

        except Exception:
            pass

        # 回退方案：使用用户目录
        user_profile = os.environ.get('USERPROFILE', '')
        if user_profile:
            folder_map = {
                'Desktop': 'Desktop',
                'Documents': 'Documents',
                'Downloads': 'Downloads',
                'Pictures': 'Pictures',
                'Music': 'Music',
                'Videos': 'Videos',
            }
            if folder_name in folder_map:
                return os.path.join(user_profile, folder_map[folder_name])

        return None


# 单例实例
_executor_instance: Optional[CommandExecutor] = None
_current_config_path: Optional[str] = None
_executor_lock = threading.Lock()


def get_executor(config_path: str = None) -> CommandExecutor:
    """获取执行器单例（支持重新加载配置，线程安全）"""
    global _executor_instance, _current_config_path
    
    with _executor_lock:
        if config_path != _current_config_path or _executor_instance is None:
            _executor_instance = CommandExecutor(config_path)
            _current_config_path = config_path
        
        return _executor_instance


def execute_command(parsed_command: Dict, config_path: str = None) -> Dict:
    """
    便捷函数 - 执行命令

    Args:
        parsed_command: 解析后的命令
        config_path: 配置文件路径

    Returns:
        执行结果
    """
    return get_executor(config_path).execute(parsed_command)


if __name__ == '__main__':
    # 测试执行器
    executor = CommandExecutor()

    test_commands = [
        {'success': True, 'action': 'open', 'target_type': 'browser', 'target': 'browser'},
        {'success': True, 'action': 'mkdir', 'target_type': 'folder', 'params': {'target': 'test_folder'}},
        {'success': True, 'action': 'launch', 'target_type': 'app', 'target': 'wechat'},
        {'success': True, 'action': 'launch', 'target_type': 'app', 'target': '夸克网盘'},
    ]

    print("=" * 50)
    print("命令执行器测试")
    print("=" * 50)

    for cmd in test_commands:
        result = executor.execute(cmd)
        print(f"\n命令: {cmd}")
        print(f"结果: {result}")
