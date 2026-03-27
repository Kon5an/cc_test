# -*- coding: utf-8 -*-
"""
应用扫描模块 - 自动检测Windows已安装应用
支持注册表扫描和文件系统扫描两种方式
"""

import os
import winreg
import re
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import threading
from log_manager import get_logger


class AppScanner:
    """应用扫描器"""

    def __init__(self, config_path: str = None):
        """
        初始化扫描器

        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.scanned_apps: Dict[str, str] = {}
        self.scan_lock = threading.Lock()
        self._cache_valid = False  # 缓存有效性标志
        self.logger = get_logger("AppScanner")

    def scan_all(self, full_scan=False) -> Dict[str, str]:
        """
        执行完整扫描（优先从注册表扫描控制面板中安装的应用，同时扫描硬盘）

        Args:
            full_scan: 是否进行全范围扫描

        Returns:
            应用映射字典 {应用名称: 可执行路径}
        """
        with self.scan_lock:
            # 如果缓存有效且不是全扫描，直接返回缓存结果
            if self._cache_valid and not full_scan and self.scanned_apps:
                self.logger.info(f"使用缓存的应用数据，共 {len(self.scanned_apps)} 个应用")
                return self.scanned_apps

            self.logger.info("正在扫描已安装应用...")
            self.scanned_apps = {}

            # 方式1：注册表扫描（主要来源）
            registry_apps = self._scan_registry()
            self.scanned_apps.update(registry_apps)

            # 方式2：文件系统扫描（作为补充，扫描更多目录）
            # 根据是否是首次扫描决定扫描范围
            fs_apps = self._scan_filesystem(full_scan)
            for name, path in fs_apps.items():
                if name not in self.scanned_apps:
                    # 再次检查是否是有效应用
                    exe_name = os.path.basename(path).lower()
                    if "unins" not in exe_name and "uninstall" not in exe_name and "maintenance" not in exe_name:
                        self.scanned_apps[name] = path

            # 执行最终去重（基于应用名称的相似度）
            self.scanned_apps = self._deduplicate_apps(self.scanned_apps)

            # 数量限制（避免过多）
            max_apps = 150 if full_scan else 100  # 全范围扫描保留更多应用
            if len(self.scanned_apps) > max_apps:
                # 按应用名称排序，保留前max_apps个
                sorted_apps = sorted(self.scanned_apps.items(), key=lambda x: x[0])
                limited_apps = {}
                for i, (name, path) in enumerate(sorted_apps):
                    if i < max_apps:
                        limited_apps[name] = path
                    else:
                        break
                self.scanned_apps = limited_apps

            # 标记缓存为有效（非全扫描时）
            if not full_scan:
                self._cache_valid = True

            self.logger.info(f"扫描完成，共找到 {len(self.scanned_apps)} 个应用")
            return self.scanned_apps

    def _deduplicate_apps(self, apps: Dict[str, str]) -> Dict[str, str]:
        """
        去重应用列表，避免重复的应用名称

        Args:
            apps: 应用映射字典

        Returns:
            去重后的应用映射字典
        """
        if not apps:
            return {}

        # 按应用名称分组，找出相似的名称
        unique_apps = {}
        processed_names = set()

        for name, path in apps.items():
            # 检查是否已经处理过相似的名称
            is_duplicate = False
            for processed_name in processed_names:
                # 如果两个名称相似度很高，认为是同一个应用
                if self._is_similar_name(name, processed_name):
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique_apps[name] = path
                processed_names.add(name)

        return unique_apps

    def _is_similar_name(self, name1: str, name2: str) -> bool:
        """
        判断两个应用名称是否相似

        Args:
            name1: 第一个应用名称
            name2: 第二个应用名称

        Returns:
            是否相似
        """
        # 特殊保护：微信、QQ、鸣潮、原神、WeGame等核心应用不进行相似性判断
        protected_apps = ['微信', 'qq', '鸣潮', '原神', 'wegame']
        name1_lower = name1.lower()
        name2_lower = name2.lower()
        
        for protected in protected_apps:
            if protected in name1_lower or protected in name2_lower:
                # 如果两个名称都包含同一个保护关键词，认为是同一个应用
                if protected in name1_lower and protected in name2_lower:
                    return True
                # 如果只有一个包含保护关键词，不认为是相似
                return False

        # 转换为小写并去除空格
        name1_lower = name1_lower.replace(' ', '')
        name2_lower = name2_lower.replace(' ', '')

        # 如果一个名称是另一个的子集，且长度差异不大
        if (name1_lower in name2_lower or name2_lower in name1_lower) and \
           abs(len(name1_lower) - len(name2_lower)) < 5:
            return True

        # 如果两个名称有大部分字符相同
        common_chars = set(name1_lower) & set(name2_lower)
        if len(common_chars) >= min(len(name1_lower), len(name2_lower)) * 0.8:
            return True

        return False

    def _scan_registry(self) -> Dict[str, str]:
        """
        从Windows注册表扫描已安装应用（控制面板中显示的应用）

        Returns:
            应用映射字典
        """
        apps = {}
        registry_paths = [
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
            r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
        ]

        # 确保保留的核心应用 - 简体中文用户常用软件
        core_apps = [
            # 办公软件
            "microsoft office", "word", "excel", "powerpoint", "wps", "wps office", "腾讯文档", "百度文库", "钉钉",
            # 通讯软件
            "微信", "wechat", "qq", "企业微信", "飞书", "tim", "skype", "zoom", "腾讯会议",
            # 浏览器
            "chrome", "谷歌浏览器", "edge", "火狐", "firefox", "360安全浏览器", "搜狗浏览器", "百度浏览器", "傲游浏览器",
            # 媒体播放器
            "腾讯视频", "爱奇艺", "优酷", "哔哩哔哩", "迅雷看看", "potplayer", "vlc", "windows media player",
            # 图像编辑
            "photoshop", "ps", "美图秀秀", "光影魔术手", "gimp", "coreldraw", "sketchup", "autocad", "3d max",
            # 压缩工具
            "winrar", "7-zip", "好压", "bandizip", "360压缩",
            # 安全软件
            "360安全卫士", "腾讯电脑管家", "卡巴斯基", "瑞星", "金山毒霸", "windows defender",
            # 开发工具
            "visual studio code", "vscode", "pycharm", "intellij idea", "eclipse", "android studio", "git", "node.js", "python",
            # 游戏平台
            "steam", "wegame", "epic games", "epic", "battlenet", "暴雪战网", "origin", "腾讯游戏", "网易游戏",
            # 下载工具
            "迅雷", "idm", "internet download manager", "比特彗星", "utorrent", "qbittorrent",
            # 其他常用工具
            "百度网盘", "腾讯微云", "坚果云", "万能五笔", "搜狗输入法", "百度输入法", "讯飞输入法", "驱动精灵", "鲁大师", "格式工厂", "daemon tools", "虚拟光驱",
            # 游戏
            "鹰角", "鸣潮", "原神", "崩坏", "梦幻西游", "王者荣耀", "和平精英", "英雄联盟", "穿越火线", "守望先锋", "炉石传说", "暗黑破坏神",
            # 其他
            "鹰角网络", "鹰角启动器", "鸣潮手游", "微信电脑版", "斗鱼", "虎牙", "quark", "bandiview", "calibre", "lyricify", "kindle", "godot", "dota", "slay"
        ]

        # 过滤掉的应用类型
        filtered_apps = [
            "uninstall", "maintenance", "update", "service", "driver",
            "microsoft visual", ".net", "framework", "redistributable",
            "update for", "hotfix", "security update", "cumulative update",
            "runtime", "sdk", "kit", "tool", "debug", "developer",
            "crash", "helper", "surrogate", "installer",
            "python", "nodejs", "ldplayer", "internet explorer", "jetbrains"
        ]

        # 过滤掉的可执行文件
        filtered_exes = [
            "crashhelper", "unins", "uninstall", "maintenance", "update",
            "service", "driver", "sdk", "runtime", "debug", "helper",
            "surrogate", "installer", "setup", "wizard",
            "extexport", "collector", "host", "autostart", "notifier",
            "plugin", "scanner", "crash", "error", "report", "test",
            "vbox", "node", "python-", "nethelper", "calibre-complete"
        ]

        for base_key, path in [
            (winreg.HKEY_LOCAL_MACHINE, registry_paths[0]),
            (winreg.HKEY_CURRENT_USER, registry_paths[0]),
            (winreg.HKEY_LOCAL_MACHINE, registry_paths[1]),
        ]:
            try:
                with winreg.OpenKey(base_key, path, 0, winreg.KEY_READ) as key:
                    num_subkeys = winreg.QueryInfoKey(key)[0]

                    for i in range(num_subkeys):
                        try:
                            subkey_name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                try:
                                    # 获取应用名称
                                    name = winreg.QueryValueEx(subkey, "DisplayName")[0]

                                    # 清洗名称（去掉版本号）
                                    cleaned_name = self._clean_app_name(name)
                                    if not cleaned_name:
                                        continue

                                    # 检查是否是核心应用
                                    is_core_app = any(core in cleaned_name.lower() for core in core_apps)

                                    # 过滤掉不需要的应用
                                    name_lower = name.lower()
                                    # 对于核心应用，不过滤，确保中文核心应用能够保留
                                    if not is_core_app and any(filter_word in name_lower for filter_word in filtered_apps):
                                        continue

                                    # 跳过重复的应用名称
                                    if cleaned_name in apps:
                                        continue

                                    # 获取安装路径
                                    install_path = None
                                    try:
                                        install_path = winreg.QueryValueEx(subkey, "InstallLocation")[0]
                                    except OSError:
                                        try:
                                            # 尝试从DisplayIcon获取路径
                                            display_icon = winreg.QueryValueEx(subkey, "DisplayIcon")[0]
                                            # DisplayIcon可能是"path,index"格式
                                            if "," in display_icon:
                                                install_path = display_icon.split(",")[0]
                                            else:
                                                install_path = display_icon
                                        except OSError:
                                            pass

                                    # 获取可执行文件
                                    if install_path and os.path.exists(install_path):
                                        exe_path = None
                                        
                                        # 检查是否是目录
                                        if os.path.isdir(install_path):
                                            # 是目录，查找主程序
                                            exe_path = self._find_main_exe_in_dir(install_path, cleaned_name)
                                        else:
                                            # 直接是可执行文件
                                            if install_path.endswith('.exe'):
                                                exe_path = install_path

                                        if exe_path and os.path.exists(exe_path) and exe_path.endswith('.exe'):
                                            # 再次检查是否是卸载程序或辅助程序
                                            exe_name = os.path.basename(exe_path).lower()
                                            
                                            # 严格过滤非主程序 - 无论是否是核心应用
                                            if any(filter_exe in exe_name for filter_exe in filtered_exes):
                                                # 对于核心应用，尝试在主目录中查找更合适的可执行文件
                                                if is_core_app and os.path.isdir(install_path):
                                                    # 在主目录中查找更合适的可执行文件
                                                    main_exe = None
                                                    for file in os.listdir(install_path):
                                                        if file.endswith('.exe'):
                                                            file_lower = file.lower()
                                                            # 检查是否是过滤的可执行文件
                                                            if not any(filter_exe in file_lower for filter_exe in filtered_exes):
                                                                # 检查是否与核心应用名称匹配
                                                                core_exe_name = cleaned_name.lower().replace(' ', '')
                                                                # 特殊处理常见应用
                                                                if core_exe_name in file_lower or any(core in file_lower for core in core_apps) or \
                                                                   ("微信" in cleaned_name and "wechat" in file_lower) or \
                                                                   ("vscode" in core_apps and "code" in file_lower):
                                                                    main_exe = os.path.join(install_path, file)
                                                                    break
                                                    if main_exe:
                                                        exe_path = main_exe
                                                        exe_name = os.path.basename(exe_path).lower()
                                                    else:
                                                        # 如果没有找到合适的可执行文件，跳过
                                                        continue
                                                else:
                                                    # 非核心应用直接跳过
                                                    continue
                                                
                                            # 检查文件大小
                                            try:
                                                file_size = os.path.getsize(exe_path)
                                                if file_size < 300000:
                                                    continue
                                            except (PermissionError, OSError):
                                                continue
                                                
                                            # 对于核心应用，额外检查
                                            if is_core_app:
                                                # 再次验证核心应用的可执行文件
                                                core_exe_name = cleaned_name.lower().replace(' ', '')
                                                if core_exe_name not in exe_name and not any(core in exe_name for core in core_apps):
                                                    continue

                                            # 添加到结果中
                                            apps[cleaned_name] = exe_path

                                except OSError:
                                    # 跳过无效项
                                    continue
                        except OSError:
                            continue

            except OSError:
                continue

        return apps

    def _scan_filesystem(self, full_scan=False) -> Dict[str, str]:
        """
        从文件系统扫描已安装应用（作为注册表扫描的补充）

        Args:
            full_scan: 是否进行全范围扫描

        Returns:
            应用映射字典
        """
        apps = {}
        
        base_scan_dirs = [
            str(Path("C:/Program Files")),
            str(Path("C:/Program Files (x86)")),
            str(Path("C:/Users")),
            str(Path("D:/Program Files")),
            str(Path("D:/Program Files (x86)"))
        ]
        
        if full_scan:
            for drive in ['C', 'D', 'E', 'F']:
                base_scan_dirs.append(str(Path(f"{drive}:/")))
            
            system_dirs = [
                str(Path("C:/Users/Public")),
                str(Path("C:/Users/Default")),
                str(Path("C:/ProgramData")),
            ]
            base_scan_dirs.extend(system_dirs)
            
            for drive in ['D', 'E', 'F']:
                for dir_name in ["Games", "Software", "Apps", "Programs"]:
                    base_scan_dirs.append(str(Path(f"{drive}:/{dir_name}")))
            
            max_apps = 100
            max_depth = 3
        else:
            max_apps = 60
            max_depth = 2

        skipped_dirs = {
            "Windows", "Microsoft", "Common Files", "System", "Drivers",
            "AMD", "Intel", "NVIDIA", "Realtek", "Broadcom",
            "InstallShield", "Windows Kits", "Microsoft SDKs",
            "dotnet", "Java", "Python", "Node.js",
            "AppData", "Local", "Roaming", "Temp", "Cache",
            "node_modules", "venv", "env", "build", "dist",
            "System32", "SysWOW64", "WinSxS", "Program Files", "Program Files (x86)",
            "$RECYCLE.BIN", "System Volume Information", "Boot", "Recovery"
        }

        found_apps_count = 0
        
        for base_dir in base_scan_dirs:
            if found_apps_count >= max_apps:
                break
                
            if not os.path.exists(base_dir):
                continue

            try:
                for root, dirs, files in os.walk(base_dir):
                    if found_apps_count >= max_apps:
                        break
                    
                    rel_path = os.path.relpath(root, base_dir)
                    current_depth = rel_path.count(os.sep) + 1 if rel_path != '.' else 0
                    
                    if current_depth >= max_depth:
                        dirs[:] = []
                        continue
                    
                    dirs[:] = [d for d in dirs if d not in skipped_dirs]
                    
                    app_name = os.path.basename(root)
                    if app_name and app_name not in skipped_dirs:
                        try:
                            main_exe = self._find_main_exe_in_dir(root, app_name)
                            if main_exe:
                                cleaned_name = self._clean_app_name(app_name)
                                if cleaned_name and cleaned_name not in apps:
                                    apps[cleaned_name] = main_exe
                                    found_apps_count += 1
                        except PermissionError:
                            self.logger.debug(f"跳过需要管理员权限的目录: {root}")
                            
            except PermissionError:
                self.logger.debug(f"跳过需要管理员权限的目录: {base_dir}")
            except OSError:
                pass

        return apps

    def _clean_app_name(self, name: str) -> str:
        """
        清洗应用名称（去掉版本号、后缀等）

        Args:
            name: 原始应用名称

        Returns:
            清洗后的应用名称，如果无效则返回空字符串
        """
        # 过滤无效的应用名称
        invalid_names = {
            'resources', 'app', 'driver-prew10', 'uninstall', 'x64', 'x86',
            'bin', 'lib', 'plugins', 'extensions', 'themes', 'skins',
            'docs', 'documentation', 'help', 'readme', 'license',
            'update', 'updater', 'setup', 'install', 'installer',
            'temp', 'tmp', 'cache', 'log', 'logs', 'data',
            'config', 'settings', 'backup', 'restore',
            '16', '32', '64', '86',  # 纯数字
            '1.0.0.21', '2.0', '3.0',  # 版本号
            'common', 'shared', 'tools', 'utils', 'utilities',
            'redist', 'runtime', 'framework', 'sdk', 'jdk', 'jre',
            'microsoft', 'windows', 'system', 'program', 'file',
            'new', 'old', 'test', 'demo', 'sample', 'example'
        }
        
        name_lower = name.lower().strip()
        
        # 过滤无效名称
        if name_lower in invalid_names:
            return ''
        
        # 过滤纯数字、纯版本号、过短的名称
        if len(name) < 2 or name.isdigit() or re.match(r'^[\d\.\-\_]+$', name):
            return ''
        
        # 过滤以数字开头的名称（通常是版本号）
        if name[0].isdigit():
            return ''
        
        # 特殊处理：微信相关名称
        if any(keyword in name_lower for keyword in ['weixin', 'wechat', '微信']):
            return '微信'
        
        # 特殊处理：QQ相关名称
        if 'qq' in name_lower and 'tencent' not in name_lower:
            if name_lower in ['qq', '腾讯qq', 'tencentqq']:
                return 'QQ'
        
        # 特殊处理：鸣潮相关名称
        if any(keyword in name_lower for keyword in ['wuthering', '鸣潮', 'wuther']):
            return '鸣潮'
        
        # 特殊处理：原神相关名称
        if any(keyword in name_lower for keyword in ['genshin', '原神', 'ys']):
            return '原神'
        
        # 特殊处理：WeGame相关名称
        if 'wegame' in name_lower:
            return 'WeGame'
        
        # 中文互联网用户常用软件特殊处理
        common_chinese_apps = {
            '钉钉': ['dingtalk', '钉钉', 'ding'],
            '腾讯会议': ['tencentmeeting', '腾讯会议', 'meeting', 'txmeeting'],
            '百度网盘': ['baidupan', '百度网盘', 'pan', 'baidu'],
            '迅雷': ['thunder', '迅雷', 'thunderbolt', 'xunlei'],
            '夸克网盘': ['quark', '夸克', 'quarkpan', 'kkwp'],
            '阿里云盘': ['aliyun', '阿里云盘', 'aliyundrive', 'alipan'],
            '哔哩哔哩': ['bilibili', 'b站', '哔哩哔哩'],
            '腾讯视频': ['tencent', '腾讯视频', 'qqvideo', 'txvideo'],
            '爱奇艺': ['iqiyi', '爱奇艺', 'iq'],
            '优酷': ['youku', '优酷'],
            '网易云音乐': ['netease', '网易云音乐', 'cloudmusic', 'neteasemusic'],
            'QQ音乐': ['qqmusic', 'QQ音乐', 'qq音乐'],
            '酷狗音乐': ['kugou', '酷狗', 'kugoumusic'],
            '酷我音乐': ['kuwo', '酷我', 'kuwomusic'],
            'WPS': ['wps', 'wps office', 'kingsoft'],
            '搜狗输入法': ['sogou', '搜狗', 'sogoupinyin', 'sgpy'],
            '百度输入法': ['baidu', '百度输入法', 'baidupinyin', 'bdpy'],
            '讯飞输入法': ['iflytek', '讯飞', 'inputmethod', 'xfpy'],
            '360安全卫士': ['360', '360safe', '安全卫士'],
            '腾讯电脑管家': ['qqpcmgr', '电脑管家', 'pcmgr', 'qqpc'],
            '雷电模拟器': ['ldplayer', '雷电', 'ldplayer9', 'ldmnq'],
            '网易UU加速器': ['uu', '网易uu', 'uu加速器', 'neteaseuu'],
            '迅游加速器': ['xunyou', '迅游', 'xunyouaccelerator'],
            'Steam': ['steam', '蒸汽平台'],
            'Epic Games': ['epic', 'epic games', 'epicgames'],
            'Battle.net': ['battlenet', '暴雪战网', 'bnet', '暴雪'],
            'Origin': ['origin', 'ea', 'ea desktop'],
            'Uplay': ['uplay', '育碧', 'ubisoft'],
            'Notion': ['notion', '诺申'],
            'Obsidian': ['obsidian', '黑曜石'],
            'Typora': ['typora', 'typora'],
            'VSCode': ['code', 'vscode', 'visual studio code', 'vsc'],
            'PyCharm': ['pycharm', 'jetbrains', 'pycharm'],
            'WebStorm': ['webstorm', 'jetbrains', 'webstorm'],
            'IDEA': ['idea', 'intellij', 'jetbrains', 'intellijidea'],
            'Clion': ['clion', 'jetbrains', 'clion'],
            'DataGrip': ['datagrip', 'jetbrains', 'datagrip'],
            'Navicat': ['navicat', 'navicat premium', 'navicat'],
            'DBeaver': ['dbeaver', 'dbeaver'],
            'SQLyog': ['sqlyog', 'sqlyog'],
            'Git': ['git', 'git'],
            'Node.js': ['node', 'nodejs', 'node.js'],
            'Python': ['python', 'python'],
            'Java': ['java', 'jdk', 'jre'],
            'Docker': ['docker', 'docker desktop'],
            'Postman': ['postman', 'postman'],
            'Fiddler': ['fiddler', 'fiddler'],
            'Wireshark': ['wireshark', 'wireshark'],
            'Chrome': ['chrome', 'google chrome', '谷歌浏览器'],
            'Firefox': ['firefox', 'mozilla firefox', '火狐浏览器'],
            'Edge': ['edge', 'microsoft edge', '微软浏览器'],
            'QQ浏览器': ['qqbrowser', 'qq浏览器', 'qqbrowser'],
            '360浏览器': ['360browser', '360浏览器', '360se'],
            '搜狗浏览器': ['sogoubrowser', '搜狗浏览器', 'sogouexplorer'],
            '猎豹浏览器': ['liebao', '猎豹浏览器', 'liebaobrowser'],
            '遨游浏览器': ['maxthon', '遨游', 'maxthon'],
            '世界之窗': ['theworld', '世界之窗', 'theworld'],
            '2345浏览器': ['2345', '2345浏览器', '2345explorer'],
            '美图秀秀': ['meitu', '美图秀秀', 'meituxiuxiu'],
            '光影魔术手': ['nEOiMAGING', '光影魔术手', 'neoimaging'],
            '格式工厂': ['formatfactory', '格式工厂', 'formatfactory'],
            'PotPlayer': ['potplayer', 'potplayer', 'daumpotplayer'],
            'VLC': ['vlc', 'vlc media player', 'vlc'],
            '暴风影音': ['baofeng', '暴风影音', 'stormplayer'],
            '迅雷影音': ['xunlei', '迅雷影音', 'xunleiplayer'],
            'QQ音乐': ['qqmusic', 'QQ音乐'],
            '酷狗音乐': ['kugou', '酷狗音乐'],
            '酷我音乐': ['kuwo', '酷我音乐'],
            '网易云音乐': ['netease', '网易云音乐', 'cloudmusic'],
            '虾米音乐': ['xiami', '虾米音乐', 'xiamimusic'],
            '千千音乐': ['qianqian', '千千音乐', 'baidumusic'],
            'QQ音乐': ['qqmusic', 'QQ音乐'],
            '全民K歌': ['qmkg', '全民k歌', 'quanming'],
            '唱吧': ['changba', '唱吧', 'changba'],
            '斗鱼': ['douyu', '斗鱼', 'douyulive'],
            '虎牙': ['huya', '虎牙', 'huyalive'],
            '哔哩哔哩': ['bilibili', '哔哩哔哩', 'b站'],
            '抖音': ['douyin', '抖音', 'tiktok'],
            '快手': ['kuaishou', '快手', 'kuaishou'],
            '小红书': ['xiaohongshu', '小红书', 'red'],
            '微博': ['weibo', '微博', 'sinaweibo'],
            '知乎': ['zhihu', '知乎', 'zhihu'],
            '豆瓣': ['douban', '豆瓣', 'douban'],
            'QQ': ['qq', '腾讯qq', 'tencentqq'],
            '微信': ['wechat', '微信', 'weixin'],
            '企业微信': ['wxwork', '企业微信', 'wechatwork'],
            '钉钉': ['dingtalk', '钉钉', 'ding'],
            '飞书': ['feishu', '飞书', 'lark'],
            '腾讯会议': ['tencentmeeting', '腾讯会议', 'meeting'],
            'Zoom': ['zoom', 'zoom', 'zoom'],
            'TeamViewer': ['teamviewer', 'teamviewer', 'tv'],
            '向日葵': ['sunlogin', '向日葵', 'sunlogin'],
            'ToDesk': ['todesk', 'todesk', 'todesk'],
            'AnyDesk': ['anydesk', 'anydesk', 'anydesk'],
            '微信开发者工具': ['wechatdevtools', '微信开发者工具', 'wechatdevtools'],
            'HBuilder': ['hbuilder', 'hbuilder', 'hbuilderx'],
            '微信小程序': ['wechatminiprogram', '微信小程序', 'miniprogram'],
            '支付宝小程序': ['alipayminiprogram', '支付宝小程序', 'alipay'],
            '百度小程序': ['baiduminiprogram', '百度小程序', 'baiduprogram'],
            '字节跳动小程序': ['bytedanceminiprogram', '字节跳动小程序', 'bytedance'],
            '360小程序': ['360miniprogram', '360小程序', '360program'],
            'QQ小程序': ['qqminiprogram', 'qq小程序', 'qqprogram'],
            '快手小程序': ['kuaishouminiprogram', '快手小程序', 'kuaishouprogram']
        }
        
        for app_name, keywords in common_chinese_apps.items():
            if any(keyword in name_lower for keyword in keywords):
                return app_name
        
        # 去掉版本号（如：软件名 2023、v1.2.3等）
        name = re.sub(r'\s+(?:\d+\.)+\d+(?:\s*\w*)?$', '', name)
        name = re.sub(r'\s+v\d+\.\d+\.\d+', '', name)
        name = re.sub(r'\s+\d{4}', '', name)

        # 去掉括号及其内容（如：软件名 (x64)）
        name = re.sub(r'\s*\([^)]*\)', '', name)

        # 去掉常见后缀
        suffixes = [' - 64bit', ' (64-bit)', ' 64bit', ' 64-bit',
                   ' - x64', ' (x64)', ' x64',
                   ' - Installer', ' Installer',
                   ' - Setup', ' Setup']
        for suffix in suffixes:
            if name.endswith(suffix):
                name = name[:-len(suffix)]

        # 去掉特殊字符
        name = name.strip()
        
        # 再次过滤无效名称
        if name.lower() in invalid_names or len(name) < 2:
            return ''

        return name

    def _find_exe_file(self, install_path: str, app_name: str) -> Optional[str]:
        """
        在应用目录中查找主程序exe文件

        Args:
            install_path: 安装目录
            app_name: 应用名称

        Returns:
            可执行文件路径或 None
        """
        try:
            # 如果直接是exe文件
            if install_path.endswith('.exe'):
                if os.path.exists(install_path):
                    return install_path
                return None

            # 扫描目录中的exe文件
            exe_files = []
            for root, dirs, files in os.walk(install_path, topdown=True):
                for file in files:
                    if file.endswith('.exe') and not file.startswith('uninst'):
                        full_path = os.path.join(root, file)
                        exe_files.append(full_path)

                # 限制扫描深度和数量
                if len(exe_files) >= 10:
                    break

            if not exe_files:
                return None

            # 根据应用名称匹配主程序
            app_name_lower = app_name.lower()
            for exe_path in exe_files:
                exe_name = os.path.basename(exe_path).lower()
                # 优先匹配：wechat.exe 匹配微信
                if app_name_lower.replace(' ', '') in exe_name:
                    return exe_path

            # 次优先：找 main.exe, app.exe 等
            for exe_path in exe_files:
                exe_name = os.path.basename(exe_path).lower()
                if any(name in exe_name for name in ['main', 'app', 'program']):
                    return exe_path

            # 默认返回第一个
            return exe_files[0]

        except Exception as e:
            print(f"查找exe文件失败 {install_path}: {e}")
            return None

    def _find_main_exe_in_dir(self, directory: str, app_name: str) -> Optional[str]:
        """
        在应用目录中智能查找主程序exe文件

        Args:
            directory: 应用安装目录
            app_name: 应用名称

        Returns:
            主程序可执行文件路径或 None
        """
        try:
            # 存储所有找到的exe文件
            exe_files = []
            
            # 优先查找根目录
            for file in os.listdir(directory):
                file_path = os.path.join(directory, file)
                if os.path.isfile(file_path) and file.endswith('.exe'):
                    exe_files.append(file_path)

            # 如果根目录没有，查找子目录
            if not exe_files:
                for root, dirs, files in os.walk(directory):
                    # 跳过常见的非主程序目录
                    if any(skip_dir in root.lower() for skip_dir in ['uninstall', 'update', 'service', 'driver', 'temp', 'cache']):
                        continue
                    
                    for file in files:
                        if file.endswith('.exe'):
                            exe_path = os.path.join(root, file)
                            exe_files.append(exe_path)
                    
                    # 限制数量
                    if len(exe_files) >= 20:
                        break

            if not exe_files:
                return None

            # 评分系统来确定主程序
            best_score = 0
            best_exe = None
            
            app_name_lower = app_name.lower().replace(' ', '')
            
            # 中文应用名称的特殊处理（增强版）
            chinese_keywords = {
                '微信': ['wechat', '微信', 'weixin', 'wx'],
                'qq': ['qq', '腾讯qq', 'tencentqq', 'txqq'],
                '腾讯视频': ['tencent', '腾讯视频', 'qqvideo', 'txvideo'],
                '爱奇艺': ['iqiyi', '爱奇艺', 'iq'],
                '优酷': ['youku', '优酷'],
                '哔哩哔哩': ['bilibili', 'b站', '哔哩哔哩', 'bilibili'],
                '钉钉': ['dingtalk', '钉钉', 'ding'],
                '腾讯会议': ['tencentmeeting', '腾讯会议', 'meeting', 'txmeeting'],
                '百度网盘': ['baidupan', '百度网盘', 'pan', 'baidu'],
                '迅雷': ['thunder', '迅雷', 'thunderbolt', 'xunlei'],
                'wps': ['wps', 'wps office', 'kingsoft', 'kingsoft office'],
                '360安全卫士': ['360', '360safe', '安全卫士', '360safe'],
                '腾讯电脑管家': ['qqpcmgr', '电脑管家', 'pcmgr', 'qqpc'],
                '搜狗输入法': ['sogou', '搜狗', 'sogoupinyin', 'sgpy'],
                '百度输入法': ['baidu', '百度输入法', 'baidupinyin', 'bdpy'],
                '讯飞输入法': ['iflytek', '讯飞', 'inputmethod', 'xfpy'],
                '鹰角': ['hypergryph', '鹰角', 'hyper', 'hg'],
                '鸣潮': ['wuthering', '鸣潮', 'wuther', 'mc'],
                '原神': ['genshin', '原神', 'genshinimpact', 'ys'],
                '崩坏': ['honkai', '崩坏', 'honkaiimpact', 'bh'],
                '梦幻西游': ['梦幻西游', 'dream', 'fantasy', 'mhxy'],
                '王者荣耀': ['王者荣耀', 'honor', 'king', 'wzry'],
                '和平精英': ['和平精英', 'pubg', 'gameforpeace', 'hpjy'],
                '英雄联盟': ['英雄联盟', 'lol', 'league', 'yxml'],
                '穿越火线': ['穿越火线', 'cf', 'crossfire', 'cyhx'],
                '守望先锋': ['守望先锋', 'overwatch', 'ow', 'swxf'],
                '炉石传说': ['炉石传说', 'hearthstone', 'hs', 'lscs'],
                '暗黑破坏神': ['暗黑破坏神', 'diablo', 'd3', 'ahps'],
                '雀魂麻将': ['mahjongsoul', '雀魂', 'jantama', 'qhmj'],
                '夸克网盘': ['quark', '夸克', 'quarkpan', 'kkwp'],
                'notion': ['notion', '诺申', 'ns'],
                'obsidian': ['obsidian', '黑曜石', 'hys'],
                '雷电模拟器': ['ldplayer', '雷电', 'ldplayer9', 'ldmnq'],
                'wegame': ['wegame', 'wegame', '腾讯游戏平台', 'txyxpt'],
                'steam': ['steam', '蒸汽', 'steam'],
                'epic': ['epic', 'epic games', 'epicgames'],
                'battle.net': ['battlenet', '暴雪战网', 'bnet', '暴雪'],
                'origin': ['origin', '起源', 'ea', 'origin'],
                'uplay': ['uplay', '育碧', 'ubisoft', 'ubisoft']
            }
            
            for exe_path in exe_files:
                score = 0
                exe_name = os.path.basename(exe_path)
                exe_name_lower = exe_name.lower()
                
                # 排除卸载程序
                if 'unins' in exe_name_lower or 'uninstall' in exe_name_lower:
                    continue
                
                # 排除维护程序
                if 'maintenance' in exe_name_lower or 'update' in exe_name_lower:
                    continue
                
                # 排除辅助程序
                if any(helper in exe_name_lower for helper in ['helper', 'support', 'tool', 'utility']):
                    continue
                
                # 应用名称匹配
                if app_name_lower in exe_name_lower:
                    score += 100
                
                # 中文应用特殊匹配
                for chinese_name, keywords in chinese_keywords.items():
                    if chinese_name in app_name_lower:
                        if any(keyword in exe_name_lower for keyword in keywords):
                            score += 150  # 给中文应用更高的优先级
                            break
                
                # 特殊文件名匹配（针对中文应用）
                special_exe_names = {
                    '微信': ['weixin', 'wechat', 'wx'],
                    'qq': ['qq', 'txqq', 'tencentqq'],
                    '鸣潮': ['launcher', 'wuther', 'mc'],
                    '原神': ['launcher', 'genshin', 'ys'],
                    '崩坏': ['launcher', 'honkai', 'bh'],
                    '雀魂麻将': ['jantama', 'mahjong', 'qhmj'],
                    '王者荣耀': ['gameforpeace', 'hpjy'],
                    '和平精英': ['gameforpeace', 'hpjy'],
                    '英雄联盟': ['client', 'league', 'yxml'],
                    '穿越火线': ['crossfire', 'cyhx'],
                    '守望先锋': ['overwatch', 'swxf'],
                    '炉石传说': ['hearthstone', 'lscs'],
                    '暗黑破坏神': ['diablo', 'ahps'],
                    '鹰角': ['hyper', 'hg'],
                    '雷电模拟器': ['dnplayer', 'ldplayer', 'ldmnq'],
                    'wegame': ['wegame', 'txyxpt'],
                    'steam': ['steam'],
                    'epic': ['epic', 'epicgames'],
                    'battle.net': ['battlenet', 'bnet', '暴雪'],
                    'origin': ['origin', 'ea']
                }
                
                for app_cn, special_names in special_exe_names.items():
                    if app_cn in app_name_lower:
                        if any(special_name in exe_name_lower for special_name in special_names):
                            score += 120  # 特殊文件名匹配加分
                            break
                
                # 常见主程序名称
                if any(main_name in exe_name_lower for main_name in ['main', 'app', 'launcher', 'start', 'run', 'program', 'client', 'game']):
                    score += 50
                
                # 路径位置（根目录优先）
                if os.path.dirname(exe_path) == directory:
                    score += 30
                
                # 文件名长度（通常主程序名称不会太长）
                if 5 <= len(exe_name) <= 30:
                    score += 20
                
                try:
                    file_size = os.path.getsize(exe_path)
                    if file_size > 1024 * 1024:
                        score += 20
                except (PermissionError, OSError):
                    pass
                
                if score > best_score:
                    best_score = score
                    best_exe = exe_path

            return best_exe if best_exe else exe_files[0]
            
        except Exception as e:
            print(f"查找主程序失败 {directory}: {e}")
            return None

    def _find_exe_in_dir(self, directory: str, max_files: int = 5) -> List[str]:
        """
        在目录中查找exe文件

        Args:
            directory: 目录路径
            max_files: 最大文件数量

        Returns:
            exe文件路径列表
        """
        exe_files = []
        try:
            for file in os.listdir(directory):
                if file.endswith('.exe'):
                    exe_files.append(os.path.join(directory, file))
                    if len(exe_files) >= max_files:
                        break

            # 如果目录下没有，检查子目录
            if not exe_files:
                for subdir in os.listdir(directory):
                    subdir_path = os.path.join(directory, subdir)
                    if os.path.isdir(subdir_path):
                        try:
                            for file in os.listdir(subdir_path):
                                if file.endswith('.exe'):
                                    exe_files.append(os.path.join(subdir_path, file))
                                    if len(exe_files) >= max_files:
                                        break
                            if exe_files:
                                break
                        except Exception:
                            # 跳过无法访问的子目录
                            pass

        except Exception as e:
            # 只记录严重错误
            if "拒绝访问" not in str(e):
                print(f"查找目录exe文件失败 {directory}: {e}")

        return exe_files

    def _extract_app_name(self, exe_path: str) -> str:
        """
        从exe路径提取应用名称

        Args:
            exe_path: 可执行文件路径

        Returns:
            应用名称
        """
        exe_name = os.path.basename(exe_path)
        name_without_ext = os.path.splitext(exe_name)[0]

        # 清洗名称
        name = re.sub(r'\d+', '', name_without_ext)  # 去掉数字
        name = re.sub(r'\s+', '', name)  # 去掉空格
        name = name.strip()

        # 如果太短或太长，使用完整名称
        if len(name) < 2 or len(name) > 20:
            return name_without_ext

        return name

    def save_to_config(self, apps: Dict[str, str]) -> bool:
        """
        保存扫描结果到配置文件

        Args:
            apps: 应用映射字典

        Returns:
            是否成功
        """
        try:
            if not self.config_path or not os.path.exists(self.config_path):
                return False

            # 读取现有配置
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)

            # 添加到配置
            config['auto_apps'] = apps

            # 写回文件
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=4)

            return True

        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def load_from_config(self) -> Dict[str, str]:
        """
        从配置文件加载应用映射

        Returns:
            应用映射字典
        """
        try:
            if not self.config_path or not os.path.exists(self.config_path):
                return {}

            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)

            return config.get('auto_apps', {})

        except Exception as e:
            print(f"加载配置失败: {e}")
            return {}


def create_app_scanner(config_path: str = None) -> AppScanner:
    """
    创建应用扫描器实例

    Args:
        config_path: 配置文件路径

    Returns:
        应用扫描器实例
    """
    return AppScanner(config_path)


# 测试代码
if __name__ == '__main__':
    scanner = create_app_scanner()

    # 执行扫描
    apps = scanner.scan_all()

    # 打印结果
    print("\n扫描到的应用：")
    for name, path in sorted(apps.items()):
        print(f"  {name}: {path}")

    # 保存配置
    if scanner.config_path:
        if scanner.save_to_config(apps):
            print("\n配置已保存")
        else:
            print("\n配置保存失败")