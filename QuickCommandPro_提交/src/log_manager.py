# -*- coding: utf-8 -*-
"""
日志管理模块 - 统一日志记录
"""

import logging
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional


class LogManager:
    """日志管理器"""

    def __init__(self, name: str = "QuickCommandPro", log_file: Optional[str] = None):
        """
        初始化日志管理器

        Args:
            name: 日志名称
            log_file: 日志文件路径（可选）
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)

        # 清除现有的处理器
        self.logger.handlers.clear()

        # 创建格式化器
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # 文件处理器（如果指定了日志文件）
        if log_file:
            try:
                # 确保日志目录存在
                log_path = Path(log_file)
                log_path.parent.mkdir(parents=True, exist_ok=True)
                
                file_handler = logging.FileHandler(log_file, encoding='utf-8')
                file_handler.setLevel(logging.DEBUG)
                file_handler.setFormatter(formatter)
                self.logger.addHandler(file_handler)
            except Exception as e:
                self.logger.warning(f"无法创建日志文件处理器: {e}")

    def debug(self, message: str):
        """记录调试信息"""
        self.logger.debug(message)

    def info(self, message: str):
        """记录信息"""
        self.logger.info(message)

    def warning(self, message: str):
        """记录警告"""
        self.logger.warning(message)

    def error(self, message: str, exc_info: bool = False):
        """
        记录错误

        Args:
            message: 错误消息
            exc_info: 是否包含异常信息
        """
        self.logger.error(message, exc_info=exc_info)

    def critical(self, message: str, exc_info: bool = False):
        """
        记录严重错误

        Args:
            message: 错误消息
            exc_info: 是否包含异常信息
        """
        self.logger.critical(message, exc_info=exc_info)

    def exception(self, message: str):
        """记录异常（包含完整的堆栈跟踪）"""
        self.logger.exception(message)


# 单例实例
_log_manager: Optional[LogManager] = None
_log_lock = threading.Lock()


def get_logger(name: str = "QuickCommandPro", log_file: Optional[str] = None) -> LogManager:
    """
    获取日志管理器单例（线程安全）

    Args:
        name: 日志名称
        log_file: 日志文件路径（可选）

    Returns:
        日志管理器实例
    """
    global _log_manager
    with _log_lock:
        if _log_manager is None:
            _log_manager = LogManager(name, log_file)
        return _log_manager


def log_error(message: str, exc_info: bool = False):
    """便捷函数 - 记录错误"""
    get_logger().error(message, exc_info)


def log_info(message: str):
    """便捷函数 - 记录信息"""
    get_logger().info(message)


def log_warning(message: str):
    """便捷函数 - 记录警告"""
    get_logger().warning(message)


def log_debug(message: str):
    """便捷函数 - 记录调试信息"""
    get_logger().debug(message)


def log_exception(message: str):
    """便捷函数 - 记录异常"""
    get_logger().exception(message)