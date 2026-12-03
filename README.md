# Zotero Word Citations

[English](README.en.md) | 中文

**面向科研写作的 AI 辅助 Zotero 文献引用管理与核查工具。**

Zotero Word Citations 是一个面向 Codex 等支持 `SKILL.md` 的 AI Agent 开发的 Skill，用于连接 Microsoft Word 论文与 Zotero 文献库，实现文献整理、动态引用插入、引用格式转换及引用准确性核查。

本项目的设计初衷是在本地后台完成文献与引用处理，尽可能避免占用鼠标、键盘或干扰用户的其他电脑操作。常规工作流程无需使用 Computer Use。

**v0.1.0 | Windows 优先支持 | MIT License**

## 核心功能

- **文献管理：** 根据 DOI、题名、作者及年份匹配文献，检索并补全缺失题录，查重后加入指定 Zotero 分类。
- **动态引用：** 将受支持的 Word 手工引用转换为原生 Zotero 动态引用，支持后续编辑、刷新和编号更新。
- **格式转换：** 根据用户或期刊要求调整引用格式，默认采用 GB/T 7714—2025。
- **文内跳转：** 为正文引用建立指向文末参考文献的蓝色超链接，统一引用及参考文献字体。
- **引用核查：** 检查错引、重号、漏项及文献对应关系，结合摘要或全文辅助判断引用是否支持正文论述。
- **原稿保护：** 默认创建编辑副本，对无法确认的引用使用红字和黄色高亮进行标记，避免错误重排。

![Skill Overview](assets/skill-overview.png)

## 运行环境

- Windows
- Microsoft Word 桌面版
- Zotero Desktop 10 或更高版本
- Zotero Word 插件
- Python 3.10+（推荐 Python 3.12）
- 支持 `SKILL.md` 的 AI Agent，例如 Codex

## 使用前的 Zotero 设置

### 1. 启用本地 API

打开 Zotero，进入：

**设置（Settings）→ 高级（Advanced）**

勾选：

**Allow other applications on this computer to communicate with Zotero**

即允许本机其他应用程序与 Zotero 通信。

使用本 Skill 时，请保持 Zotero 桌面客户端运行。无需申请 Zotero 网站 API Key。

### 2. 检查 Word 插件

在 Zotero 的设置中检查文字处理软件插件是否已安装，并确认 Microsoft Word 中的 Zotero 选项卡能够正常使用。

### 3. 首次写入授权

当 AI 首次尝试新增或修改 Zotero 文献条目，且没有有效的写入授权时，Zotero 会弹出权限确认窗口：

- **Allow：** 允许本次写入。
- **Always Allow：** 始终允许，可供后续任务复用授权。
- **Deny：** 拒绝本次写入。

为了尽可能避免干扰用户的电脑操作，本 Skill 默认通过本地 API 和程序接口执行任务，不主动控制鼠标和键盘。

在用户确认授权前，文献库写入操作将暂停。当前版本默认由用户手动处理授权弹窗，等待超时后停止本次写入。

若后续启用 Computer Use 辅助授权模式，则须由用户明确授权并指定授权选项，不得擅自授予写入权限。

对于长期使用本 Skill 的用户，可以根据自身安全需求选择 Always Allow，以减少重复授权。

详细说明见 [授权与恢复机制](references/authorization.md)。

![Zotero Authorization](assets/zotero-authorization.png)

## 安装与使用

1. 下载本仓库，将完整的 `zotero-word-citations` 文件夹放入 AI Agent 的 skills 目录。
2. 在该文件夹中安装依赖：

   `py -3.12 -m pip install -r requirements-windows.txt`

3. 如需读取本地 PDF 进行引用内容核查，额外安装：

   `py -3.12 -m pip install -r requirements-content-audit.txt`

安装完成后，即可通过自然语言调用 Skill。

**使用示例：**

> 使用 $zotero-word-citations 整理这篇 Word 论文的参考文献，补全 Zotero 中缺失的文献条目，将手工引用转换为动态引用，按照 GB/T 7714—2025 调整格式，并标记可能存在的错引。

也可以单独要求文献补全、格式转换、建立文内跳转或只读引用核查。

## 注意事项

本项目为 AI 辅助工具，而非适用于所有论文的一键全自动转换程序。复杂文档和存在歧义的引用可能需要进一步确认，文献内容核查不能替代科研人员的专业判断。

当前版本已完成 156 项本地自动化测试，并进行了真实 Word 论文的引用处理验证。完整测试记录及功能边界见 [Validation](references/validation.md)。

处理过程中产生的文件默认保留在论文所在目录下，可能包含私人论文和文献库信息，请勿直接公开。

本项目采用 [MIT License](LICENSE)，第三方代码及样式许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

