# -*- coding: utf-8 -*-
"""
命令解析模块 v3.0 - 智能自然语言解析
修复同义词识别 + 模糊匹配

优化要点：
1. 动作同义词映射（打开/启动/运行等）
2. 应用名模糊匹配（支持部分匹配）
3. 优先级匹配系统命令 + 应用名
"""

import re
import json
import threading
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field


# ============================================================================
# 数据类定义
# ============================================================================

@dataclass
class ParsedCommand:
    """解析后的命令结构"""
    success: bool
    action: str = ''
    target_type: str = ''
    target: str = ''
    params: Dict = field(default_factory=dict)
    raw: str = ''
    cleaned: str = ''
    error: str = ''
    suggestion: str = ''
    confidence: float = 0.0
    candidates: List = field(default_factory=list)
    need_selection: bool = False


# ============================================================================
# 动作同义词配置
# ============================================================================

ACTION_SYNONYMS = {
    # 打开/启动类
    'open': ['打开', '启动', '运行', '开启', '执行', 'launch', 'run', 'start'],

    # 创建类
    'create': ['创建', '新建', '建立', 'make', 'new', 'add'],

    # 删除类
    'delete': ['删除', '移除', '移掉', 'remove', 'delete', 'del'],

    # 系统操作类
    'system': ['关机', '重启', '注销', '锁定', 'shutdown', 'restart', 'logout', 'lock'],

    # 帮助类
    'help': ['帮助', 'help', '?', '?'],

    # 清除类
    'clear': ['清空', 'clear', '清除'],
}


# ============================================================================
# 关键词到标准动作映射（反向查找）
# ============================================================================

KEYWORD_TO_ACTION = {}
for action, keywords in ACTION_SYNONYMS.items():
    for keyword in keywords:
        KEYWORD_TO_ACTION[keyword.lower()] = action


# ============================================================================
# 停用词管理
# ============================================================================

class StopwordsManager:
    """停用词管理器"""

    STOPWORDS_CN = {
        # 礼貌用语（保持原样）
        '请帮', '帮我一下', '麻烦',

        # 程度/语气词
        '点儿', '有点', '稍微', '比较', '挺', '非常',
        '可以吗', '能够吗', '想要', '希望', '需要',

        # 疑问词（句尾）
        '啊呀', '吧哦', '嘛呢',

        # 时间词（无实际意义时）
        '现在', '马上', '立刻', '稍后',
    }

    STOPWORDS_EN = {
        'please', 'help', 'me', 'can', 'could', 'would', 'should',
        'want', 'need', 'try', 'let', 'just', 'now', 'the', 'a', 'an',
        'i', 'you', 'he', 'she', 'it', 'we', 'they',
        'my', 'your', 'his', 'her', 'its', 'our', 'their',
    }

    @classmethod
    def remove_stopwords(cls, text: str) -> str:
        """移除停用词"""
        result = text

        for word in cls.STOPWORDS_CN:
            result = result.replace(word, '')

        for word in cls.STOPWORDS_EN:
            pattern = r'\b' + word + r'\b'
            result = re.sub(pattern, '', result, flags=re.IGNORECASE)

        return result.strip()

    @classmethod
    def normalize_expression(cls, text: str) -> str:
        """标准化表达方式"""
        result = text

        # 表达转换
        expressions = [
            ('开一下', '打开'),
            ('开个', '打开'),
            ('进入', '打开'),
            ('访问', '打开'),
            ('建个', '创建'),
            ('建一个', '创建'),
            ('弄个', '创建'),
            ('弄一个', '创建'),
            ('添加', '创建'),
            ('增加', '创建'),
            ('删掉', '删除'),
            ('移除', '删除'),
            ('移掉', '删除'),
        ]

        for variant, standard in expressions:
            result = result.replace(variant, standard)

        return result


# ============================================================================
# 核心解析引擎
# ============================================================================

class SmartCommandParser:
    """智能命令解析器"""

    def __init__(self, config_path: str = None):
        """
        初始化解析器

        Args:
            config_path: 配置文件路径（用于读取已配置应用）
        """
        self.config_path = config_path
        self.configured_apps = self._load_configured_apps()
        self.stopwords = StopwordsManager

    def _load_configured_apps(self) -> Dict[str, str]:
        """从配置文件加载已配置的应用"""
        apps = {}

        if not self.config_path:
            return apps

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)

                # 收集所有可启动的应用
                if 'auto_apps' in config:
                    apps.update(config['auto_apps'])
                if 'learned_apps' in config:
                    apps.update(config['learned_apps'])
                if 'apps' in config:
                    for app_key, app_info in config['apps'].items():
                        if isinstance(app_info, dict):
                            apps[app_key] = app_info.get('path', '')
                        else:
                            apps[app_key] = str(app_info)

        except Exception as e:
            print(f"加载配置失败: {e}")

        return apps

    def parse(self, text: str) -> ParsedCommand:
        """
        解析自然语言命令

        Args:
            text: 用户输入的命令文本

        Returns:
            解析结果
        """
        raw_text = text.strip()

        if not raw_text:
            return ParsedCommand(
                success=False,
                error='命令不能为空',
                raw=raw_text
            )

        # 步骤1：预处理（标准化表达）
        normalized = self.stopwords.normalize_expression(raw_text)

        # 步骤2：移除停用词（但保留原始文本用于识别）
        cleaned = self.stopwords.remove_stopwords(normalized)

        # 如果清洗后为空，使用原始文本（如"帮助"、"？"等单字命令）
        if not cleaned:
            cleaned = raw_text

        # 步骤3：识别动作关键词（使用标准化后的文本）
        action, remaining_text = self._extract_action(cleaned)

        if not action:
            # 没有识别到动作，尝试模糊匹配应用
            return self._fuzzy_match_app(raw_text, cleaned)

        # 步骤4：根据动作类型进行解析
        if action == 'open':
            return self._parse_open(remaining_text, raw_text, cleaned)
        elif action == 'create':
            return self._parse_create(remaining_text, raw_text, cleaned)
        elif action == 'delete':
            return self._parse_delete(remaining_text, raw_text, cleaned)
        elif action == 'system':
            return self._parse_system(remaining_text, raw_text, cleaned)
        elif action == 'help':
            return ParsedCommand(
                success=True,
                action='help',
                target_type='show',
                raw=raw_text,
                cleaned=cleaned
            )
        elif action == 'clear':
            return ParsedCommand(
                success=True,
                action='clear',
                target_type='log',
                raw=raw_text,
                cleaned=cleaned
            )
        else:
            return ParsedCommand(
                success=False,
                error=f'未知的操作: {action}',
                raw=raw_text,
                cleaned=cleaned,
                suggestion='输入"帮助"查看可用命令'
            )

    def _extract_action(self, text: str) -> Tuple[Optional[str], str]:
        """
        从文本中提取动作

        Returns:
            (动作类型, 剩余文本）
        """
        text_lower = text.lower()

        # 遍历关键词，找到第一个匹配的
        for keyword, action in KEYWORD_TO_ACTION.items():
            if keyword in text_lower:
                # 移除动作词，返回剩余文本
                remaining = text_lower.replace(keyword, '', 1)
                return action, remaining.strip()

        return None, text

    def _parse_open(self, remaining: str, raw: str, cleaned: str) -> ParsedCommand:
        """解析打开操作"""
        # 检查是否是盘符（严格：必须是字母+盘）
        # 格式：C盘、D盘、C:盘等
        drive_match = re.match(r'^([a-z]):?\s*盘$', remaining, re.IGNORECASE)
        if drive_match:
            drive = drive_match.group(1).upper()
            return ParsedCommand(
                success=True,
                action='open',
                target_type='drive',
                target=drive,
                params={'target': drive},
                raw=raw,
                cleaned=cleaned,
                confidence=0.9
            )

        # 检查是否是系统文件夹
        folder_map = {
            '桌面': 'desktop', 'document': 'documents', '文档': 'documents',
            '下载': 'downloads', 'picture': 'pictures', '图片': 'pictures',
            'music': 'music', '音乐': 'music', 'video': 'videos', '视频': 'videos',
        }
        for folder_name, folder_key in folder_map.items():
            if folder_name in remaining:
                return ParsedCommand(
                    success=True,
                    action='open',
                    target_type=folder_key,
                    raw=raw,
                    cleaned=cleaned,
                    confidence=0.85
                )

        # 检查是否是浏览器
        if any(word in remaining for word in ['浏览器', 'browser', 'chrome', 'edge', 'firefox']):
            browser_type = self._identify_browser(remaining)
            return ParsedCommand(
                success=True,
                action='open',
                target_type=browser_type,
                raw=raw,
                cleaned=cleaned,
                confidence=0.9
            )

        # 检查是否是自定义路径
        path_match = re.match(r'^路径[:\s]*(.+)', remaining)
        if path_match:
            path = path_match.group(1).strip()
            return ParsedCommand(
                success=True,
                action='open_path',
                target_type='path',
                target=path,
                params={'target': path},
                raw=raw,
                cleaned=cleaned,
                confidence=0.8
            )

        # 模糊匹配应用名
        app_match = self._fuzzy_match_app_name(remaining)
        if app_match:
            confidence = app_match['confidence']
            
            if confidence >= 0.8:
                return ParsedCommand(
                    success=True,
                    action='launch',
                    target_type='app',
                    target=app_match['name'],
                    params={'target': app_match['name'], 'app_path': app_match['path']},
                    raw=raw,
                    cleaned=cleaned,
                    confidence=confidence
                )
            else:
                candidates = self._get_top_candidates(remaining, top_n=3)
                if candidates:
                    return ParsedCommand(
                        success=True,
                        action='launch',
                        target_type='app',
                        target=remaining,
                        params={'target': remaining},
                        raw=raw,
                        cleaned=cleaned,
                        confidence=confidence,
                        candidates=candidates,
                        need_selection=True
                    )

        candidates = self._get_top_candidates(remaining, top_n=3)
        return ParsedCommand(
            success=True,
            action='launch',
            target_type='app',
            target=remaining,
            params={'target': remaining},
            raw=raw,
            cleaned=cleaned,
            confidence=0.3,
            candidates=candidates,
            need_selection=len(candidates) > 0
        )

    def _identify_browser(self, text: str) -> str:
        """识别浏览器类型"""
        text_lower = text.lower()
        if 'chrome' in text_lower:
            return 'chrome'
        elif 'edge' in text_lower:
            return 'edge'
        elif 'firefox' in text_lower:
            return 'firefox'
        else:
            return 'browser'

    def _parse_create(self, remaining: str, raw: str, cleaned: str) -> ParsedCommand:
        """解析创建操作"""
        # 提取目标名称
        folder_keywords = ['文件夹', '目录', 'folder', 'dir']
        file_keywords = ['文件', 'file']

        is_folder = any(kw in remaining for kw in folder_keywords)
        is_file = any(kw in remaining for kw in file_keywords)

        # 移除关键词，提取名称
        name = remaining
        for kw in folder_keywords + file_keywords:
            name = name.replace(kw, '')

        name = name.strip()

        if not name:
            return ParsedCommand(
                success=False,
                error='请指定要创建的名称',
                raw=raw,
                cleaned=cleaned
            )

        if is_folder:
            return ParsedCommand(
                success=True,
                action='mkdir',
                target_type='folder',
                target=name,
                params={'target': name},
                raw=raw,
                cleaned=cleaned
            )
        elif is_file:
            return ParsedCommand(
                success=True,
                action='touch',
                target_type='file',
                target=name,
                params={'target': name},
                raw=raw,
                cleaned=cleaned
            )
        else:
            return ParsedCommand(
                success=False,
                error=f'请指定创建的类型（文件夹或文件）',
                raw=raw,
                cleaned=cleaned
            )

    def _parse_delete(self, remaining: str, raw: str, cleaned: str) -> ParsedCommand:
        """解析删除操作"""
        folder_keywords = ['文件夹', '目录', 'folder', 'dir']
        file_keywords = ['文件', 'file']

        is_folder = any(kw in remaining for kw in folder_keywords)
        is_file = any(kw in remaining for kw in file_keywords)

        # 移除关键词，提取名称
        name = remaining
        for kw in folder_keywords + file_keywords:
            name = name.replace(kw, '')

        name = name.strip()

        if not name:
            return ParsedCommand(
                success=False,
                error='请指定要删除的名称',
                raw=raw,
                cleaned=cleaned
            )

        if is_folder:
            return ParsedCommand(
                success=True,
                action='delete',
                target_type='folder',
                target=name,
                params={'target': name},
                raw=raw,
                cleaned=cleaned
            )
        elif is_file:
            return ParsedCommand(
                success=True,
                action='delete',
                target_type='file',
                target=name,
                params={'target': name},
                raw=raw,
                cleaned=cleaned
            )
        else:
            return ParsedCommand(
                success=False,
                error=f'请指定删除的类型（文件夹或文件）',
                raw=raw,
                cleaned=cleaned
            )

    def _parse_system(self, remaining: str, raw: str, cleaned: str) -> ParsedCommand:
        """解析系统操作"""
        # 检查整个命令（包括原始文本）
        full_text = raw.lower()
        remaining_lower = remaining.lower()

        if any(word in full_text for word in ['关机', 'shutdown']):
            return ParsedCommand(
                success=True,
                action='system',
                target_type='shutdown',
                raw=raw,
                cleaned=cleaned
            )
        elif any(word in full_text for word in ['重启', 'restart']):
            return ParsedCommand(
                success=True,
                action='system',
                target_type='restart',
                raw=raw,
                cleaned=cleaned
            )
        elif any(word in full_text for word in ['注销', 'logout']):
            return ParsedCommand(
                success=True,
                action='system',
                target_type='logout',
                raw=raw,
                cleaned=cleaned
            )
        elif any(word in full_text for word in ['锁定', 'lock']):
            return ParsedCommand(
                success=True,
                action='system',
                target_type='lock',
                raw=raw,
                cleaned=cleaned
            )

        return ParsedCommand(
            success=False,
            error=f'未知的系统操作',
            raw=raw,
            cleaned=cleaned
        )

    def _get_top_candidates(self, text: str, top_n: int = 3) -> List[Dict]:
        """
        获取最接近的N个候选应用

        Args:
            text: 用户输入的应用名部分
            top_n: 返回的候选数量

        Returns:
            候选列表，每个元素包含 name, path, confidence, score
        """
        if not text or not self.configured_apps:
            return []

        text_lower = text.lower().strip()
        text_len = len(text_lower)

        if text_len < 1:
            return []

        candidates = []

        for app_name, app_path in self.configured_apps.items():
            app_name_lower = app_name.lower()
            app_len = len(app_name_lower)

            score = 0

            if app_name_lower == text_lower:
                score = 100
            elif app_name_lower.startswith(text_lower):
                match_ratio = text_len / app_len
                score = 70 + int(match_ratio * 20)
            elif text_lower in app_name_lower:
                score = 60
            elif app_name_lower in text_lower:
                score = 50
            else:
                import difflib
                ratio = difflib.SequenceMatcher(None, text_lower, app_name_lower).ratio()
                if ratio > 0.5:
                    score = int(ratio * 50)

            if score > 0:
                if text_lower in app_path.lower():
                    score += 10
                if abs(app_len - text_len) <= 2:
                    score += 5

            if score > 0:
                candidates.append({
                    'name': app_name,
                    'path': app_path,
                    'confidence': score / 100,
                    'score': score
                })

        candidates.sort(key=lambda x: x['score'], reverse=True)

        return candidates[:top_n]

    def _fuzzy_match_app_name(self, text: str) -> Optional[Dict]:
        """
        模糊匹配应用名（优化版）

        Args:
            text: 用户输入的应用名部分

        Returns:
            匹配结果或 None
        """
        if not text or not self.configured_apps:
            return None

        text_lower = text.lower().strip()
        text_len = len(text_lower)
        
        # 如果输入太短，不进行模糊匹配
        if text_len < 2:
            return None

        best_match = None
        best_score = 0

        for app_name, app_path in self.configured_apps.items():
            app_name_lower = app_name.lower()
            app_len = len(app_name_lower)

            # 计算匹配分数（优化版）
            score = 0

            # 1. 完全匹配：100分
            if app_name_lower == text_lower:
                score = 100
            # 2. 前缀匹配：90分（优先级高于包含匹配）
            elif app_name_lower.startswith(text_lower):
                # 根据匹配长度计算分数，匹配越长分数越高
                match_ratio = text_len / app_len
                score = 70 + int(match_ratio * 20)
            # 3. 文本包含：60分
            elif text_lower in app_name_lower:
                score = 60
            # 4. 包含匹配：50分
            elif app_name_lower in text_lower:
                score = 50

            # 5. 路径匹配：额外加分
            if score > 0:
                if text_lower in app_path.lower():
                    score += 10
                # 长度相似度加分
                if abs(app_len - text_len) <= 2:
                    score += 5

            if score > best_score:
                best_score = score
                best_match = {
                    'name': app_name,
                    'path': app_path,
                    'confidence': score / 100
                }

        # 提高阈值，减少误匹配
        # 只返回分数达到80分以上的匹配结果
        if best_match and best_score >= 80:
            return best_match
        return None

    def _fuzzy_match_app(self, raw_text: str, cleaned: str) -> ParsedCommand:
        """
        当没有识别到动作时，尝试模糊匹配应用

        Returns:
            解析结果
        """
        app_match = self._fuzzy_match_app_name(cleaned)

        if app_match:
            return ParsedCommand(
                success=True,
                action='launch',
                target_type='app',
                target=app_match['name'],
                params={'target': app_match['name']},
                raw=raw_text,
                cleaned=cleaned,
                confidence=app_match['confidence']
            )

        return ParsedCommand(
            success=False,
            error=f'无法识别的命令',
            raw=raw_text,
            cleaned=cleaned,
            suggestion='输入"帮助"查看可用命令'
        )

    def get_help_text(self) -> str:
        """获取帮助文本"""
        help_text = """
[ QuickCommand Pro 命令帮助 ]

[ 基础命令 ]
  打开浏览器      - 打开默认浏览器
  打开桌面        - 打开桌面文件夹
  打开D盘          - 打开D盘 (支持 A-Z)
  创建文件夹 <名>   - 创建新文件夹
  创建文件 <名>     - 创建新文件
  删除文件 <名>     - 删除文件
  删除文件夹 <名>   - 删除文件夹

[ 应用启动 ]
  打开/启动 <应用名> - 启动已配置的应用
  支持: 夸克网盘、Steam、微信、QQ等

[ 动作同义词 ]
  支持: 打开、启动、运行、开启、执行

[ 快捷键 ]
  Enter - 执行命令
  Up/Down - 浏览历史
  Esc - 清空输入
  Tab - 查看建议

[ 帮助 ]
  帮助 / ? / help - 显示此帮助

---
QuickCommand Pro v3.0 - 智能命令助手
"""
        return help_text


# ============================================================================
# 兼容层 - 保持旧接口
# ============================================================================

class CommandParser(SmartCommandParser):
    """命令解析器 - 兼容旧接口"""

    def parse(self, command_text: str) -> Dict:
        """解析命令，返回字典格式（兼容旧接口）"""
        result = super().parse(command_text)
        return {
            'success': result.success,
            'action': result.action,
            'target_type': result.target_type,
            'target': result.target,
            'params': result.params,
            'raw': result.raw,
            'cleaned': result.cleaned,
            'error': result.error,
            'suggestion': result.suggestion,
            'confidence': result.confidence
        }


# 单例与便捷函数
# ============================================================================

_parser_instance: Optional[SmartCommandParser] = None
_current_config_path: Optional[str] = None
_parser_lock = threading.Lock()


def get_parser(config_path: str = None) -> SmartCommandParser:
    """获取解析器单例（支持重新加载配置，线程安全）"""
    global _parser_instance, _current_config_path
    
    with _parser_lock:
        if config_path != _current_config_path or _parser_instance is None:
            _parser_instance = SmartCommandParser(config_path)
            _current_config_path = config_path
        
        return _parser_instance


def parse_command(command_text: str, config_path: str = None) -> Dict:
    """便捷函数 - 解析命令"""
    return get_parser(config_path).parse(command_text)


# ============================================================================
# 测试代码
# ============================================================================

if __name__ == '__main__':
    # 配置测试
    import os
    import tempfile

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        f.write('''
        {
            "auto_apps": {
                "微信": "C:\\\\Program Files\\\\WeChat\\\\WeChat.exe",
                "夸克网盘": "D:\\\\Software\\\\System_Util\\\\Quark\\\\quark.exe",
                "Steam": "D:\\\\Games\\\\Steam\\\\steam.exe"
            },
            "learned_apps": {},
            "apps": {}
        }
        ''')

    # 创建解析器
    parser = SmartCommandParser(f.name)

    # 测试用例
    test_cases = [
        # 动作同义词测试
        ('打开微信', 'launch', '微信'),
        ('启动微信', 'launch', '微信'),
        ('运行Steam', 'launch', 'Steam'),
        ('开启夸克', 'launch', '夸克网盘'),
        ('执行notepad', 'launch', 'notepad'),

        # 模糊匹配测试
        ('打开夸克', 'launch', '夸克网盘'),
        ('启动网盘', 'launch', '夸克网盘'),

        # 系统命令测试
        ('关机', 'system', 'shutdown'),
        ('重启电脑', 'system', 'restart'),
        ('锁定屏幕', 'system', 'lock'),

        # 错误处理测试
        ('这是什么', None, None),
        ('打开不存在的应用', 'launch', None),

        # 帮助测试
        ('帮助', 'help', 'show'),
        ('help', 'help', 'show'),
        ('?', 'help', 'show'),

        # 其他命令
        ('打开浏览器', 'open', 'browser'),
        ('打开D盘', 'open', 'D'),
        ('创建文件夹 test', 'mkdir', 'test'),
        ('删除文件 test.txt', 'delete', 'test.txt'),
    ]

    print("=" * 60)
    print("命令解析器测试")
    print("=" * 60)

    success_count = 0
    total_count = len(test_cases)

    for input_text, expected_action, expected_target in test_cases:
        result = parser.parse(input_text)

        # 判断解析是否正确
        is_correct = False
        if result.success:
            if expected_action:
                if result.action == expected_action:
                    is_correct = True
                    if expected_target and expected_target not in result.target:
                        # 模糊匹配时检查目标是否包含
                        if expected_target in result.params.get('target', ''):
                            is_correct = True
            elif expected_action is None:
                is_correct = True

        if is_correct:
            success_count += 1
            print(f"[OK]   Input: {input_text}")
            print(f"      Action: {result.action}, Target: {result.target}, Confidence: {result.confidence:.2f}")
        else:
            print(f"[X]    Input: {input_text}")
            print(f"      Error: {result.error}")

    print("\n" + "=" * 60)
    print(f"测试结果: {success_count}/{total_count} 通过")
    print("=" * 60)

    # 打印帮助
    print("\n" + parser.get_help_text())

    # 清理测试文件
    os.unlink(f.name)
