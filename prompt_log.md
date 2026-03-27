# QuickCommand Pro - AI 辅助开发记录

## 开发流程说明

本项目采用"ChatGPT 生成 Prompt → Trae/ClaudeCode 执行实现"的协作模式进行开发。具体流程如下：

1. **需求分析**：向 ChatGPT 描述项目需求，让其生成详细的开发 Prompt
2. **任务分发**：将 Prompt 提交给 Trae 或 ClaudeCode 执行具体编码工作
3. **迭代优化**：根据执行结果反馈问题，持续沟通修复 Bug 和完善功能

***

## 记录一：项目初始化与架构设计

### 1.1 需求描述（给 ChatGPT）

我向 ChatGPT 描述了项目需求：

> 我想开发一个 Windows 平台的命令助手，用户输入"打开微信"、"启动Steam"这样的自然语言命令，程序能自动找到并启动对应应用。要求：
>
> - 不使用 AI API，通过规则匹配实现
> - 支持模糊匹配
> - 自动扫描系统已安装应用
> - 有 GUI 界面

### 1.2 ChatGPT 生成的 Prompt

ChatGPT 为我生成了详细的开发方案，包括：

- 项目架构设计（parser、executor、scanner、gui 四大模块）
- 技术选型建议（Python + Tkinter + winreg）
- 核心算法思路（同义词映射 + 编辑距离匹配）

### 1.3 Trae 执行过程

我将 ChatGPT 的方案提交给 Trae 执行：

**我的指令：**

> 根据 ChatGPT 的方案，创建项目基础结构，实现 parser.py 和 executor.py 的核心功能

**Trae 执行结果：**

- 创建了完整的项目目录结构
- 实现了 `parser.py` 的命令解析逻辑
- 实现了 `executor.py` 的应用启动逻辑
- 创建了基础的 `gui.py` 界面

### 1.4 我的调整

测试后发现几个问题：

1. 模糊匹配太宽松，输入"warframe"会匹配到"WeGame"
2. 应用扫描遗漏了很多常用软件

我让 Trae 调整了匹配阈值，并优化了扫描逻辑。

***

## 记录二：PyInstaller 打包问题修复

### 2.1 问题发现

打包后的程序首次运行时报错：

```
Failed to remove temporary directory:
C:\Users\ADMINI~1\AppData\Local\Temp\_MEI63122
```

### 2.2 问题分析（与 ClaudeCode 沟通）

**我的提问：**

> 程序首次运行时出现临时目录删除失败的错误，请问是什么原因？

**ClaudeCode 分析：**
这个问题出现在首次运行时调用 `restart_program()` 重启进程的场景。PyInstaller 的 onefile 模式下，程序运行时会解压到临时目录 `_MEIxxxx`。当调用重启逻辑时：

1. 旧进程退出，PyInstaller bootloader 尝试清理临时目录
2. 新进程同时启动，正在使用同一个临时目录
3. 产生冲突，删除失败

### 2.3 解决方案

**ClaudeCode 建议：**
移除重启逻辑，首次运行时直接初始化并继续执行。

**修改代码：**

```python
# common.py - 修改前
def initialize_app(...):
    ...
    return True  # 需要重启

# main.py - 修改前
if initialize_app(config_path):
    restart_program()
    return

# common.py - 修改后
def initialize_app(...):
    ...
    return True  # 仅表示是首次运行

# main.py - 修改后
initialize_app(config_path)  # 直接初始化，继续执行
```

### 2.4 验证结果

重新打包后测试，首次运行不再报错，问题解决。

***

## 记录三：代码问题诊断与修复

### 3.1 问题发现

**我向 Trae 提问：**

> 扫描项目代码，分析存在的问题

**Trae 分析结果：**

1. **线程安全问题**：单例模式在多线程环境下不安全
2. **异常处理宽泛**：多处使用裸 `except:`
3. **资源泄漏风险**：配置文件写入不是原子操作
4. **硬编码问题**：百度网址、字体名称写死在代码中

### 3.2 修复过程

我让 Trae 按优先级逐一修复：

**修复 1：线程安全**

```python
# 添加线程锁
import threading
_parser_lock = threading.Lock()

def get_parser(config_path=None):
    with _parser_lock:
        # 单例创建逻辑
```

**修复 2：异常处理**

```python
# 修改前
except:
    pass

# 修改后
except PermissionError:
    pass
except OSError:
    pass
```

**修复 3：原子写入**

```python
# 使用临时文件 + 移动
temp_fd, temp_path = tempfile.mkstemp(...)
with os.fdopen(temp_fd, 'w') as f:
    json.dump(config, f)
shutil.move(temp_path, config_path)
```

**修复 4：配置外置**

```json
// config.json
{
  "settings": {
    "default_browser_url": "https://www.baidu.com",
    "font_fallback": ["Microsoft YaHei", "SimHei", "Segoe UI"]
  }
}
```

***

## 记录四：智能提示功能（部分实现）

### 4.1 功能需求

**我向 Trae 描述：**

> 请在应用匹配系统基础上增加"智能提示体验优化"：
>
> 1. 输入未匹配时：提示"未找到应用"，并给出最接近的3个候选
> 2. 输入模糊时：不直接执行，而是提示用户选择
> 3. 输出格式优化

### 4.2 Trae 执行结果

Trae 添加了相关代码：

**parser.py：**

- 新增 `_get_top_candidates()` 方法，基于相似度获取前3个候选
- 在 `ParsedCommand` 数据类中添加 `candidates` 和 `need_selection` 字段

**executor.py：**

- 新增 `_format_candidates_hint()` 格式化候选提示
- 新增 `execute_selection()` 方法执行用户选择

**gui.py：**

- 新增 `_show_selection_dialog()` 候选选择对话框
- 新增 `_execute_selected_candidate()` 执行选中项

### 4.3 实际效果

代码已实现，但触发条件比较严格：

```python
# 只有当匹配置信度 < 0.8 时才会弹出候选选择
if confidence >= 0.8:
    # 直接执行，不弹窗
else:
    # 返回候选列表，弹出选择对话框
```

**实际测试结果：**

- 大部分常用应用都能精确匹配（置信度 >= 0.8），直接启动
- 只有输入非常模糊或应用名相似度高时，才会触发候选选择
- 功能存在但日常使用中感知不明显

### 4.4 我的调整

目前保持现状，因为：

1. 匹配算法效果已经不错，大部分情况都能正确识别
2. 减少用户选择步骤，提升效率
3. 如果后续需要，可以降低阈值让候选选择更频繁触发

***

## 开发总结

### 协作模式效果

| 环节               | 工具                | 作用            |
| ---------------- | ----------------- | ------------- |
| 需求分析 & Prompt 生成 | ChatGPT           | 理解需求，生成详细开发方案 |
| 代码实现 & Bug 修复    | Trae / ClaudeCode | 执行具体编码工作      |
| 测试验证             | 人工                | 发现问题，反馈调整     |

### 完成的功能

- ✅ 自然语言命令解析（支持中英文同义词）
- ✅ 应用自动扫描（注册表 + 文件系统）
- ✅ 模糊匹配（基于编辑距离和子串匹配）
- ✅ 学习功能（记住用户选择的应用路径）
- ✅ GUI 界面（Tkinter）
- ✅ PyInstaller 打包
- ⚠️ 智能候选提示（已实现，触发条件较严格）

### 心得体会

这种"ChatGPT 规划 + Trae/ClaudeCode 执行"的模式效率很高：

1. **ChatGPT 擅长**：理解模糊需求、生成结构化方案、解释技术概念
2. **Trae/ClaudeCode 擅长**：执行具体编码、修复 Bug、重构代码
3. **人工负责**：需求确认、测试验证、最终决策

***

*记录时间：2026年3月27日*
