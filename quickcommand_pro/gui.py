# -*- coding: utf-8 -*-
"""
GUI界面模块 - QuickCommand Pro
现代化Tkinter界面实现
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, font
import threading
from datetime import datetime
from typing import Callable, Optional, List
import json
import os


def get_available_font(preferred_fonts: List[str]) -> str:
    """
    获取可用的字体
    
    Args:
        preferred_fonts: 优先字体列表
        
    Returns:
        第一个可用的字体名称
    """
    available_fonts = font.families()
    for font_name in preferred_fonts:
        if font_name in available_fonts:
            return font_name
    return 'TkDefaultFont'


class QuickCommandGUI:
    """QuickCommand Pro 主界面 - 现代化UI设计"""

    def __init__(self, config_path: str = None):
        """
        初始化GUI

        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config = self._load_config()

        # 命令处理回调
        self.on_command_execute: Optional[Callable] = None

        # 执行器引用（用于学习功能）
        self.executor = None

        # 历史命令
        self.command_history = []
        self.history_index = -1

        # 命令历史记录文件
        if config_path:
            self.history_file = os.path.join(os.path.dirname(config_path), 'history.txt')
        else:
            self.history_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'history.txt')
        self._load_history()

        # 扫描状态
        self.scanning = False
        self.scan_window = None

        # 创建主窗口
        self.root = tk.Tk()
        self._setup_window()
        self._create_widgets()
        self._bind_events()

    def _load_config(self) -> dict:
        """加载配置"""
        default_config = {
            'settings': {
                'window_width': 600,
                'window_height': 450,
                'font_family': 'Microsoft YaHei',
                'font_fallback': ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'Segoe UI'],
                'font_size': 10,
                'log_max_lines': 100
            }
        }

        if self.config_path and os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    loaded_config = json.load(f)
                    for key in loaded_config:
                        if key in default_config:
                            if isinstance(default_config[key], dict):
                                default_config[key].update(loaded_config[key])
                            else:
                                default_config[key] = loaded_config[key]
                        else:
                            default_config[key] = loaded_config[key]
            except Exception:
                pass

        return default_config

    def _setup_styles(self):
        """配置ttk样式"""
        style = ttk.Style()
        
        # 设置主题
        style.theme_use('clam')  # 使用clam主题作为基础
        
        # 主框架样式
        style.configure('Modern.TFrame',
                      background='#f5f5f5')
        
        # 标题框架样式
        style.configure('Title.TFrame',
                      background='#f5f5f5')
        
        # 输入框架样式
        style.configure('Input.TFrame',
                      background='#f5f5f5')
        
        # 日志框架样式
        style.configure('Log.TFrame',
                      background='#f5f5f5')
        
        # 状态栏样式
        style.configure('Status.TFrame',
                      background='#e0e0e0',
                      relief=tk.SUNKEN)
        
        # 标题标签样式
        style.configure('Title.TLabel',
                      background='#f5f5f5',
                      foreground='#333333')
        
        # 副标题标签样式
        style.configure('Subtitle.TLabel',
                      background='#f5f5f5',
                      foreground='#666666')
        
        # 快捷键标签样式
        style.configure('Shortcut.TLabel',
                      background='#f5f5f5',
                      foreground='#666666')
        
        # 日志标题标签样式
        style.configure('LogTitle.TLabel',
                      background='#f5f5f5',
                      foreground='#333333')
        
        # 状态栏标签样式
        style.configure('Status.TLabel',
                      background='#e0e0e0',
                      foreground='#333333')
        
        # 分隔符标签样式
        style.configure('Separator.TLabel',
                      background='#e0e0e0',
                      foreground='#999999')
        
        # 计数器标签样式
        style.configure('Counter.TLabel',
                      background='#e0e0e0',
                      foreground='#333333')
        
        # 输入框样式
        style.configure('Modern.TEntry',
                      fieldbackground='#ffffff',
                      foreground='#000000',
                      padding=5,
                      relief=tk.FLAT,
                      borderwidth=1,
                      lightcolor='#cccccc',
                      darkcolor='#999999',
                      focuscolor='#0078d7',
                      focuswidth=2)
        
        # 按钮样式
        style.configure('Modern.TButton',
                      background='#0078d7',
                      foreground='#ffffff',
                      padding=5,
                      relief=tk.FLAT,
                      borderwidth=0,
                      focuscolor='#005a9e',
                      focuswidth=2)
        
        # 按钮悬停效果
        style.map('Modern.TButton',
                 background=[('active', '#005a9e')],
                 foreground=[('active', '#ffffff')])

    def _setup_window(self):
        """设置窗口属性"""
        settings = self.config.get('settings', {})
        width = settings.get('window_width', 600)
        height = settings.get('window_height', 450)

        self.root.title("QuickCommand Pro - 智能命令助手")
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(400, 300)

        # 居中显示
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        
        # 设置窗口图标（如果有）
        # self.root.iconbitmap("icon.ico")
        
        # 配置ttk样式
        self._setup_styles()

    def _create_widgets(self):
        """创建界面组件 - 现代化布局"""
        settings = self.config.get('settings', {})
        font_fallback = settings.get('font_fallback', ['Microsoft YaHei', 'SimHei', 'Segoe UI'])
        font_family = get_available_font(font_fallback)
        font_size = settings.get('font_size', 10)
        default_font = (font_family, font_size)

        main_frame = ttk.Frame(self.root, padding="20", style='Modern.TFrame')
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_frame = ttk.Frame(main_frame, style='Title.TFrame')
        title_frame.pack(fill=tk.X, pady=(0, 20))

        title_label = ttk.Label(
            title_frame,
            text="QuickCommand Pro",
            font=(font_family, 20, 'bold'),
            style='Title.TLabel'
        )
        title_label.pack(pady=5)

        subtitle_label = ttk.Label(
            title_frame,
            text="智能命令助手 - 本地运行",
            font=(font_family, 11),
            style='Subtitle.TLabel'
        )
        subtitle_label.pack()

        # ==================== 中部输入区 ====================
        input_frame = ttk.Frame(main_frame, style='Input.TFrame')
        input_frame.pack(fill=tk.X, pady=(0, 20))

        # 输入框容器
        entry_container = ttk.Frame(input_frame)
        entry_container.pack(fill=tk.X, pady=5)

        # 输入框和补全提示的容器
        self.entry_frame = ttk.Frame(entry_container)
        self.entry_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 15))

        # 补全提示标签（放在输入框后方）
        self.completion_label = ttk.Label(
            self.entry_frame,
            font=(font_family, 12),
            foreground='#999999',  # 灰色显示
            background='#ffffff'  # 与输入框背景一致
        )
        self.completion_label.pack(side=tk.LEFT, fill=tk.BOTH, padx=(10, 0))

        # 输入框（放在补全标签上方，透明背景）
        self.command_entry = ttk.Entry(
            self.entry_frame,
            font=(font_family, 12),
            style='Modern.TEntry'
        )
        self.command_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 0))
        # 确保输入框在补全标签的上层
        self.command_entry.lift(self.completion_label)

        # 自动补全功能
        self._setup_autocomplete()

        # 占位符文本
        self._set_placeholder("输入命令，例如：打开浏览器、创建文件夹 test、启动 vscode")

        # 执行按钮
        self.execute_btn = ttk.Button(
            entry_container,
            text="执行",
            command=self._on_execute,
            style='Modern.TButton',
            width=12
        )
        self.execute_btn.pack(side=tk.RIGHT, padx=5)

        # 快捷键提示
        shortcut_label = ttk.Label(
            input_frame,
            text="Enter 执行  ↑↓ 历史  Esc 清空  Tab 建议",
            font=(font_family, 9),
            foreground='#666666',
            style='Shortcut.TLabel'
        )
        shortcut_label.pack(anchor=tk.W, pady=(8, 0))

        # ==================== 底部日志区 ====================
        log_frame = ttk.Frame(main_frame, style='Log.TFrame')
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        log_label = ttk.Label(
            log_frame,
            text="执行日志:",
            font=(font_family, 10, 'bold'),
            style='LogTitle.TLabel'
        )
        log_label.pack(anchor=tk.W, pady=(0, 5))

        # 滚动文本框容器
        text_container = ttk.Frame(log_frame)
        text_container.pack(fill=tk.BOTH, expand=True)

        # 添加边框
        border_frame = ttk.Frame(text_container, borderwidth=1, relief=tk.SUNKEN)
        border_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(
            border_frame,
            font=('Consolas', font_size + 1),
            wrap=tk.WORD,
            state=tk.DISABLED,
            background='#000000',  # 黑色背景
            foreground='#00ff00',  # 绿色字体，类似终端
            insertbackground='white',
            spacing1=3,
            spacing3=3,
            padx=10,
            pady=10
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 垂直滚动条
        scrollbar = ttk.Scrollbar(
            border_frame,
            orient=tk.VERTICAL,
            command=self.log_text.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        # 配置日志文本标签样式
        self.log_text.tag_configure('success', foreground='#00ff00')  # 绿色
        self.log_text.tag_configure('error', foreground='#ff0000')  # 红色
        self.log_text.tag_configure('info', foreground='#00ffff')  # 青色
        self.log_text.tag_configure('warning', foreground='#ffff00')  # 黄色
        self.log_text.tag_configure('timestamp', foreground='#00ff80')  # 青绿色

        # ==================== 底部状态栏 ====================
        status_frame = ttk.Frame(self.root, style='Status.TFrame')
        status_frame.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_var = tk.StringVar(value="就绪 | 输入 '帮助' 或 '?' 查看可用命令")
        status_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            relief=tk.SUNKEN,
            anchor=tk.W,
            font=(font_family, 9),
            style='Status.TLabel'
        )
        status_label.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)

        # 添加分隔符
        separator = ttk.Label(status_frame, text="|", style='Separator.TLabel')
        separator.pack(side=tk.LEFT, padx=5)

        # 命令计数器
        self.cmd_count_var = tk.StringVar(value="命令: 0")
        cmd_count_label = ttk.Label(
            status_frame,
            textvariable=self.cmd_count_var,
            font=(font_family, 9),
            style='Counter.TLabel'
        )
        cmd_count_label.pack(side=tk.RIGHT, padx=10)

    def _set_placeholder(self, text: str):
        """设置输入框占位符"""
        self.command_entry.insert(0, text)
        self.command_entry.config(foreground='#888888')

        def on_focus_in(event):
            if self.command_entry.get() == text:
                self.command_entry.delete(0, tk.END)
                self.command_entry.config(foreground='black')

        def on_focus_out(event):
            if not self.command_entry.get():
                self.command_entry.insert(0, text)
                self.command_entry.config(foreground='#888888')

        self.command_entry.bind('<FocusIn>', on_focus_in)
        self.command_entry.bind('<FocusOut>', on_focus_out)

    def _bind_events(self):
        """绑定事件"""
        # Enter 键执行
        self.command_entry.bind('<Return>', lambda e: self._on_execute())

        # Escape 键清空输入
        self.command_entry.bind('<Escape>', lambda e: self.command_entry.delete(0, tk.END))

        # 上下键浏览历史
        self.command_entry.bind('<Up>', self._on_history_up)
        self.command_entry.bind('<Down>', self._on_history_down)

        # Tab 键自动补全（可扩展）
        self.command_entry.bind('<Tab>', self._on_tab_complete)

    def _on_execute(self):
        """执行按钮点击事件"""
        command = self.command_entry.get().strip()

        if not command or command == "输入命令，例如：打开浏览器、创建文件夹 test、启动 vscode":
            self._log("请输入命令", 'warning')
            return

        # 添加到历史
        if command not in self.command_history:
            self.command_history.append(command)
            self.cmd_count_var.set(f"命令: {len(self.command_history)}")
        self.history_index = len(self.command_history)

        # 记录到历史文件
        self._save_to_history(command)

        # 记录执行
        self._log(f"> {command}", 'info')

        # 清空输入框
        self.command_entry.delete(0, tk.END)

        # 更新状态
        self.status_var.set("执行中...")

        # 在新线程中执行命令（避免阻塞UI）
        if self.on_command_execute:
            thread = threading.Thread(
                target=self._execute_in_thread,
                args=(command,),
                daemon=True
            )
            thread.start()

    def _execute_in_thread(self, command: str):
        """在后台线程执行命令"""
        try:
            result = self.on_command_execute(command)
            self.root.after(0, lambda: self._handle_result(result))
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._log(f"执行异常: {err}", 'error'))

    def _handle_result(self, result: dict):
        """处理执行结果"""
        if result.get('need_selection'):
            candidates = result.get('candidates', [])
            if candidates:
                self._show_selection_dialog(candidates)
            return

        if result.get('need_learn'):
            self._show_learn_dialog(result.get('app_name', ''))
            return

        if result.get('success'):
            message = result.get('message', '执行成功')
            if result.get('clear_log'):
                self._clear_log()
            else:
                self._log(message, 'success')
            self.status_var.set("执行成功")
        else:
            message = result.get('message', '执行失败')
            hint = result.get('hint', '')
            suggestion = result.get('suggestion', '')
            self._log(message, 'error')
            if hint:
                self._log(hint, 'warning')
            if suggestion:
                self._log(suggestion, 'warning')
            self.status_var.set("执行失败")

    def _show_selection_dialog(self, candidates: list):
        """
        显示候选选择对话框

        Args:
            candidates: 候选列表 [{'name': ..., 'path': ...}, ...]
        """
        dialog = tk.Toplevel(self.root)
        dialog.title("选择应用")
        dialog.transient(self.root)
        dialog.grab_set()

        dialog.geometry("400x300")
        dialog.resizable(False, False)

        x = self.root.winfo_x() + (self.root.winfo_width() - 400) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 300) // 2
        dialog.geometry(f"+{x}+{y}")

        ttk.Label(dialog, text="找到多个匹配项，请选择:", font=('Microsoft YaHei', 11)).pack(pady=10)

        list_frame = ttk.Frame(dialog)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        listbox = tk.Listbox(
            list_frame,
            font=('Microsoft YaHei', 10),
            selectmode=tk.SINGLE,
            yscrollcommand=scrollbar.set
        )
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=listbox.yview)

        for i, cand in enumerate(candidates):
            listbox.insert(tk.END, f"{i+1}. {cand['name']}")

        if candidates:
            listbox.selection_set(0)

        def on_select():
            selection = listbox.curselection()
            if selection:
                selected = candidates[selection[0]]
                dialog.destroy()
                self._execute_selected_candidate(selected)
            else:
                messagebox.showwarning("提示", "请选择一个应用")

        def on_cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=15)

        ttk.Button(btn_frame, text="确定", command=on_select, width=10).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="取消", command=on_cancel, width=10).pack(side=tk.LEFT, padx=10)

        listbox.bind('<Double-Button-1>', lambda e: on_select())
        listbox.bind('<Return>', lambda e: on_select())

        dialog.wait_window()

    def _execute_selected_candidate(self, candidate: dict):
        """
        执行用户选择的候选应用

        Args:
            candidate: 选中的候选 {'name': ..., 'path': ...}
        """
        if not self.executor:
            self._log("执行器未初始化", 'error')
            return

        try:
            result = self.executor.execute_selection(candidate)
            self._handle_result(result)
        except Exception as e:
            self._log(f"执行失败: {str(e)}", 'error')

    def _log(self, message: str, level: str = 'info'):
        """
        记录日志

        Args:
            message: 日志消息
            level: 日志级别 (success, error, info, warning)
        """
        self.log_text.config(state=tk.NORMAL)

        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] ", 'timestamp')
        self.log_text.insert(tk.END, f"{message}\n", level)

        settings = self.config.get('settings', {})
        max_lines = settings.get('log_max_lines', 100)
        lines = int(self.log_text.index('end-1c').split('.')[0])
        if lines > max_lines:
            self.log_text.delete('1.0', f'{lines - max_lines}.0')

        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _clear_log(self):
        """清空日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete('1.0', tk.END)
        self.log_text.config(state=tk.DISABLED)
        self._log("日志已清空", 'info')

    def _on_history_up(self, event):
        """向上浏览历史命令"""
        if self.command_history and self.history_index > 0:
            self.history_index -= 1
            self.command_entry.delete(0, tk.END)
            self.command_entry.insert(0, self.command_history[self.history_index])
        return "break"

    def _on_history_down(self, event):
        """向下浏览历史命令"""
        if self.history_index < len(self.command_history) - 1:
            self.history_index += 1
            self.command_entry.delete(0, tk.END)
            self.command_entry.insert(0, self.command_history[self.history_index])
        else:
            self.history_index = len(self.command_history)
            self.command_entry.delete(0, tk.END)
        return "break"

    def _on_tab_complete(self, event):
        """Tab 自动补全"""
        self.apply_suggestion()
        return "break"

    def _show_learn_dialog(self, app_name: str):
        """显示学习对话框"""
        settings = self.config.get('settings', {})
        font_family = settings.get('font_family', 'Microsoft YaHei')
        font_size = settings.get('font_size', 10)

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Learn Command: {app_name}")
        dialog.geometry("450x180")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - 450) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 180) // 2
        dialog.geometry(f"+{x}+{y}")

        label = tk.Label(
            dialog,
            text=f"App '{app_name}' not found.\nEnter the program path:",
            font=(font_family, font_size)
        )
        label.pack(padx=20, pady=(20, 10))

        path_var = tk.StringVar()
        path_entry = tk.Entry(dialog, textvariable=path_var, width=55, font=('Consolas', font_size))
        path_entry.pack(padx=20, pady=5)
        path_entry.focus_set()

        btn_frame = tk.Frame(dialog)
        btn_frame.pack(pady=15)

        def on_browse():
            from tkinter import filedialog
            filepath = filedialog.askopenfilename(
                title=f"Select {app_name} executable",
                filetypes=[("Executable files", "*.exe"), ("All files", "*.*")]
            )
            if filepath:
                path_var.set(filepath)

        def on_save():
            path = path_var.get().strip()
            if not path:
                self._log("Path cannot be empty", 'error')
                return

            if self.executor:
                result = self.executor.save_learned_app(app_name, path)
                if result.get('success'):
                    self._log(f"Learned: {app_name} -> {path}", 'success')
                    self.status_var.set(f"Learned: {app_name}")
                else:
                    self._log(result.get('message', 'Save failed'), 'error')
            else:
                self._log("Executor not available", 'error')

            dialog.destroy()

        def on_cancel():
            self._log(f"Skipped learning: {app_name}", 'warning')
            self.status_var.set("Cancelled")
            dialog.destroy()

        browse_btn = tk.Button(btn_frame, text="Browse...", command=on_browse, width=10)
        browse_btn.pack(side=tk.LEFT, padx=5)

        save_btn = tk.Button(btn_frame, text="Save", command=on_save, width=10)
        save_btn.pack(side=tk.LEFT, padx=5)

        cancel_btn = tk.Button(btn_frame, text="Cancel", command=on_cancel, width=10)
        cancel_btn.pack(side=tk.LEFT, padx=5)

        path_entry.bind('<Return>', lambda e: on_save())
        path_entry.bind('<Escape>', lambda e: on_cancel())

    def _setup_autocomplete(self):
        """设置自动补全功能"""
        # 自动补全下拉菜单
        self.autocomplete_listbox = None
        self.autocomplete_items = []
        self.autocomplete_index = -1

        # 绑定按键事件
        self.command_entry.bind('<KeyRelease>', self._on_key_release)
        self.command_entry.bind('<Up>', self._on_up_key)
        self.command_entry.bind('<Down>', self._on_down_key)
        self.command_entry.bind('<Return>', self._on_return_key)
        self.command_entry.bind('<Escape>', self._on_escape_key)

        # 点击其他地方关闭自动补全
        self.root.bind('<Button-1>', self._on_root_click)

    def _get_all_apps(self):
        """获取所有应用名称"""
        apps = set()

        # 从auto_apps获取
        auto_apps = self.config.get('auto_apps', {})
        apps.update(auto_apps.keys())

        # 从learned_apps获取
        learned_apps = self.config.get('learned_apps', {})
        apps.update(learned_apps.keys())

        # 从apps获取
        apps_config = self.config.get('apps', {})
        for app_key, app_info in apps_config.items():
            if isinstance(app_info, dict):
                apps.add(app_info.get('name', app_key))
            else:
                apps.add(app_key)

        return list(apps)

    def _fuzzy_match(self, query, items, threshold=0.4):
        """前缀匹配"""
        matches = []
        query_lower = query.lower()

        for item in items:
            item_lower = item.lower()
            # 前缀匹配
            if item_lower.startswith(query_lower):
                # 匹配长度越长，分数越高
                match_length = len(query_lower)
                total_length = len(item_lower)
                score = 1.0 - (total_length - match_length) / total_length
                matches.append((score, item))

        # 按相似度排序
        matches.sort(reverse=True, key=lambda x: x[0])
        return [item for _, item in matches][:10]  # 最多返回10个结果

    def get_suggestion(self, text, apps):
        """
        获取补全文本
        
        Args:
            text: 用户输入的文本
            apps: 应用列表
            
        Returns:
            补全文本（如 "ame"）
        """
        # 常见命令前缀
        prefixes = ['打开', '启动', '运行', '打开应用', '启动应用', '运行应用']
        
        # 移除前缀
        clean_text = text
        for prefix in prefixes:
            if text.startswith(prefix):
                clean_text = text[len(prefix):].strip()
                break
        
        # 提取最后一个词作为匹配关键词
        words = clean_text.split()
        if not words:
            return ""
        
        keyword = words[-1]
        if not keyword:
            return ""
        
        # 查找以关键词开头的应用（忽略大小写）
        keyword_lower = keyword.lower()
        for app in apps:
            app_lower = app.lower()
            if app_lower.startswith(keyword_lower):
                # 返回补全文本
                return app[len(keyword):]
        
        return ""

    def apply_suggestion(self):
        """
        应用补全
        """
        text = self.command_entry.get()
        if not text:
            return
        
        # 常见命令前缀
        prefixes = ['打开', '启动', '运行', '打开应用', '启动应用', '运行应用']
        
        # 移除前缀
        clean_text = text
        prefix = ""
        for p in prefixes:
            if text.startswith(p):
                prefix = p
                clean_text = text[len(p):].strip()
                break
        
        # 提取最后一个词作为匹配关键词
        words = clean_text.split()
        if not words:
            return
        
        keyword = words[-1]
        if not keyword:
            return
        
        # 获取所有应用
        apps = self._get_all_apps()
        
        # 查找以关键词开头的应用（忽略大小写）
        keyword_lower = keyword.lower()
        for app in apps:
            app_lower = app.lower()
            if app_lower.startswith(keyword_lower):
                # 构建新文本
                if prefix:
                    new_text = f"{prefix} {app}"
                else:
                    new_text = app
                
                self.command_entry.delete(0, tk.END)
                self.command_entry.insert(0, new_text)
                self.completion_label.config(text='')
                self._hide_autocomplete()
                return

    def on_text_change(self, event):
        """
        监听输入变化
        """
        self._on_key_release(event)

    def _on_key_release(self, event):
        """按键释放事件"""
        if event.keycode in (16, 17, 18, 37, 38, 39, 40, 13, 27):
            return

        text = self.command_entry.get()
        if not text:
            self._hide_autocomplete()
            self.completion_label.config(text='')
            return

        # 获取所有应用
        all_apps = self._get_all_apps()
        
        # 获取补全文本
        suggestion = self.get_suggestion(text, all_apps)
        
        if suggestion:
            # 显示补全文本
            self.completion_label.config(text=text + suggestion)
        else:
            self.completion_label.config(text='')
            self._hide_autocomplete()

    def _show_autocomplete(self, items):
        """显示自动补全下拉菜单"""
        # 隐藏之前的下拉菜单
        self._hide_autocomplete()

        # 创建下拉菜单
        self.autocomplete_items = items
        self.autocomplete_index = -1

        # 获取输入框位置
        x = self.command_entry.winfo_rootx()
        y = self.command_entry.winfo_rooty() + self.command_entry.winfo_height()
        width = self.command_entry.winfo_width()

        # 创建列表框
        self.autocomplete_listbox = tk.Listbox(
            self.root,
            width=width // 8,  # 估算字符宽度
            height=min(5, len(items)),
            font=(self.config.get('settings', {}).get('font_family', 'Microsoft YaHei'), 10)
        )

        # 填充列表
        for item in items:
            self.autocomplete_listbox.insert(tk.END, item)

        # 显示列表框
        self.autocomplete_listbox.place(x=x, y=y, width=width)

        # 绑定列表框事件
        self.autocomplete_listbox.bind('<Button-1>', self._on_autocomplete_click)
        self.autocomplete_listbox.bind('<Return>', self._on_autocomplete_return)

    def _hide_autocomplete(self):
        """隐藏自动补全下拉菜单"""
        if self.autocomplete_listbox:
            self.autocomplete_listbox.destroy()
            self.autocomplete_listbox = None
        self.autocomplete_items = []
        self.autocomplete_index = -1
        self.completion_label.config(text='')

    def _on_up_key(self, event):
        """上键事件"""
        if self.autocomplete_listbox and self.autocomplete_items:
            self.autocomplete_index = (self.autocomplete_index - 1) % len(self.autocomplete_items)
            self.autocomplete_listbox.selection_clear(0, tk.END)
            self.autocomplete_listbox.selection_set(self.autocomplete_index)
            self.autocomplete_listbox.activate(self.autocomplete_index)
        return 'break'

    def _on_down_key(self, event):
        """下键事件"""
        if self.autocomplete_listbox and self.autocomplete_items:
            self.autocomplete_index = (self.autocomplete_index + 1) % len(self.autocomplete_items)
            self.autocomplete_listbox.selection_clear(0, tk.END)
            self.autocomplete_listbox.selection_set(self.autocomplete_index)
            self.autocomplete_listbox.activate(self.autocomplete_index)
        return 'break'

    def _on_return_key(self, event):
        """回车键事件"""
        if self.autocomplete_listbox and self.autocomplete_items and self.autocomplete_index >= 0:
            selected_item = self.autocomplete_items[self.autocomplete_index]
            self._select_autocomplete_item(selected_item)
            return 'break'
        return None

    def _on_escape_key(self, event):
        """ESC键事件"""
        self._hide_autocomplete()
        return 'break'

    def _on_root_click(self, event):
        """点击根窗口事件"""
        if event.widget != self.command_entry and event.widget != self.autocomplete_listbox:
            self._hide_autocomplete()

    def _on_autocomplete_click(self, event):
        """点击自动补全项事件"""
        if self.autocomplete_listbox:
            index_tuple = self.autocomplete_listbox.curselection()
            if index_tuple:
                selected_item = self.autocomplete_items[index_tuple[0]]
                self._select_autocomplete_item(selected_item)

    def _on_autocomplete_return(self, event):
        """自动补全项回车键事件"""
        if self.autocomplete_listbox:
            index_tuple = self.autocomplete_listbox.curselection()
            if index_tuple:
                selected_item = self.autocomplete_items[index_tuple[0]]
                self._select_autocomplete_item(selected_item)

    def _select_autocomplete_item(self, item):
        """选择自动补全项"""
        text = self.command_entry.get()
        # 常见命令前缀
        prefixes = ['打开', '启动', '运行', '打开应用', '启动应用', '运行应用']
        prefix = ''
        for p in prefixes:
            if text.startswith(p):
                prefix = p
                break

        if prefix:
            new_text = f"{prefix} {item}"
        else:
            # 默认为"打开"
            new_text = f"打开 {item}"

        self.command_entry.delete(0, tk.END)
        self.command_entry.insert(0, new_text)
        self._hide_autocomplete()
        self.completion_label.config(text='')
        self.command_entry.focus_set()

    def _load_history(self):
        """从文件加载历史记录"""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    lines = f.readlines()[-100:]
                    # 去重并保持顺序
                    seen = set()
                    unique_lines = []
                    for line in reversed(lines):
                        stripped = line.strip()
                        if stripped and stripped not in seen:
                            seen.add(stripped)
                            unique_lines.insert(0, stripped)
                    self.command_history = unique_lines
                    self.history_index = len(self.command_history)
                    if hasattr(self, 'cmd_count_var'):
                        self.cmd_count_var.set(f"命令: {len(self.command_history)}")
        except Exception as e:
            print(f"加载历史记录失败: {e}")

    def _save_to_history(self, command: str):
        """保存命令到历史文件"""
        try:
            with open(self.history_file, 'a', encoding='utf-8') as f:
                f.write(f"{command}\n")
        except Exception as e:
            print(f"保存历史记录失败: {e}")

    def show_scanning_window(self, message="正在扫描应用..."):
        """
        显示扫描中窗口

        Args:
            message: 扫描中显示的消息
        """
        if self.scanning or self.scan_window:
            return

        self.scanning = True
        self.scan_window = tk.Toplevel(self.root)
        self.scan_window.title("扫描中")
        self.scan_window.geometry("300x120")
        self.scan_window.resizable(False, False)
        self.scan_window.transient(self.root)
        self.scan_window.grab_set()

        # 居中显示
        self.scan_window.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - 300) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 120) // 2
        self.scan_window.geometry(f"+{x}+{y}")

        # 扫描消息
        scan_label = ttk.Label(
            self.scan_window,
            text=message,
            font=(self.config.get('settings', {}).get('font_family', 'Microsoft YaHei'), 11)
        )
        scan_label.pack(pady=30)

        # 进度条
        self.scan_progress = ttk.Progressbar(
            self.scan_window,
            mode='indeterminate',
            length=250
        )
        self.scan_progress.pack(pady=10)
        self.scan_progress.start()

        # 禁止关闭窗口
        def on_closing():
            pass
        self.scan_window.protocol("WM_DELETE_WINDOW", on_closing)

    def hide_scanning_window(self):
        """
        隐藏扫描中窗口
        """
        if self.scan_window:
            self.scan_progress.stop()
            self.scan_window.destroy()
            self.scan_window = None
        self.scanning = False

    def run(self):
        """运行主循环"""
        self._log("QuickCommand Pro 已启动", 'success')
        self._log("输入 '帮助' 或 '?' 查看可用命令", 'info')
        self._log("-" * 50, 'info')

        self.command_entry.focus_set()
        self.root.mainloop()


def create_gui(config_path: str = None) -> QuickCommandGUI:
    """
    创建GUI实例

    Args:
        config_path: 配置文件路径

    Returns:
        GUI 实例
    """
    return QuickCommandGUI(config_path)


if __name__ == '__main__':
    app = create_gui()
    app.run()