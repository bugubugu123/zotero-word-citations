# Zotero Word Citations

[![最新正式发行版本](https://img.shields.io/github/v/release/bugubugu123/zotero-word-citations?label=Latest%20release)](https://github.com/bugubugu123/zotero-word-citations/releases/latest)
[![发行附件累计下载次数](https://img.shields.io/github/downloads/bugubugu123/zotero-word-citations/total?label=Release%20asset%20downloads)](https://github.com/bugubugu123/zotero-word-citations/releases)
[![License](https://img.shields.io/github/license/bugubugu123/zotero-word-citations)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D4)](#运行环境)
[![Tests](https://github.com/bugubugu123/zotero-word-citations/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/bugubugu123/zotero-word-citations/actions/workflows/tests.yml)

下载徽章统计 GitHub 所有发行版本的附件下载次数（包括安装 ZIP 和校验文件），并非仅安装包下载次数，更不代表安装量、独立用户数或实际使用人数。徽章使用公开统计，不增加用户追踪代码。

[English](README.en.md) | 中文

**面向科研写作的 AI 辅助 Zotero 文献引用管理与核查工具。**

少一点重复操作，多一点时间思考。

Zotero Word Citations 是一个面向 Codex 等支持 `SKILL.md` 的 AI Agent 开发的 Skill，用于连接 Microsoft Word 论文与 Zotero 文献库，实现文献整理、动态引用插入、引用格式转换及引用准确性核查。

本项目的设计初衷是在本地后台完成文献与引用处理，尽可能避免占用鼠标、键盘或干扰用户的其他电脑操作。常规工作流程无需使用 Computer Use。

**v0.1.2 | Windows 优先支持 | MIT License**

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

用户可以在首次使用前完成 Zotero 写入预授权。选择 Always Allow 后，Skill 可在后续任务中复用有效授权，从而减少重复弹窗。常规工作流程无需 Computer Use；涉及授权确认的操作由用户自行决定。

通信设置只开启本地连接；Zotero 写入授权决定能否修改文库；Computer Use 权限只决定宿主能否操作界面，三者不能互相替代。宿主支持且用户明确允许时，可用 Computer Use 辅助复杂 Word 修复、窗口定位或视觉检查；本版本不会代点 Zotero 授权选项。

详细说明见 [授权与恢复机制](references/authorization.md)。

![Zotero Authorization](assets/zotero-authorization.png)

## 安装与使用

1. 从 [最新正式发行版](https://github.com/bugubugu123/zotero-word-citations/releases/latest) 下载版本化 ZIP，将其中完整的 `zotero-word-citations` 文件夹放入 AI Agent 的 skills 目录。
2. 在该文件夹中安装依赖：

   `py -3.12 -m pip install -r requirements-windows.txt`

3. 如需读取本地 PDF 进行引用内容核查，额外安装：

   `py -3.12 -m pip install -r requirements-content-audit.txt`

4. **可选初始化：** Zotero 运行且通信已启用后，在 Skill 目录运行：

   `py -3.12 scripts/local_auth.py authorize`

   该命令只请求授权，不创建测试文献，也不修改现有条目。由你选择 Allow、Always Allow 或 Deny；独立预授权中的普通 Allow 不会保存，命令退出后不能供下一次任务复用。选择 Always Allow 且安全存储成功后，才可复用缓存授权。

   `py -3.12 scripts/local_auth.py status` 仅查看是否有本地缓存，不能保证 Zotero 仍接受它。`py -3.12 scripts/local_auth.py forget` 只删除本 Skill 的本地缓存，不撤销 Zotero 服务端授权。

   默认等待 300 秒。拒绝、失败或超时会停止相应写入并保留任务回执；可选 `--report` 保存独立预授权回执，恢复方法见 [授权与恢复](references/authorization.md)。

安装完成后，即可通过自然语言调用 Skill。

**使用示例：**

> 使用 $zotero-word-citations 整理这篇 Word 论文的参考文献，补全 Zotero 中缺失的文献条目，将手工引用转换为动态引用，按照 GB/T 7714—2025 调整格式，并标记可能存在的错引。

也可以单独要求文献补全、格式转换、建立文内跳转或只读引用核查。

## 版本检查、更新与回滚

每个新任务启动时，默认联网核实 [GitHub 最新正式版](https://github.com/bugubugu123/zotero-word-citations/releases/latest)。同一任务内的后续命令默认沿用 24 小时缓存。只有正式 Release 参与判断，单独修改 main 不会触发用户更新。

| 版本变化 | 使用时会发生什么 |
|---|---|
| v0.1.1 → v0.1.2 | 同一系列的补丁会列出具体修复和变更，用户可以继续工作。已提醒的同一版本默认不再打扰 |
| v0.1.x → v0.2.0 或 v0.2.3，或 v0.x → v1.0.0 | 已确认跨系列更新时暂停旧版任务。安装受支持版本并重新加载后继续 |
| 网络异常且没有已确认的升级要求 | 显示 **当前版本未经确认**，仍可继续本次任务 |
| 已确认需要跨系列升级，随后离线 | 保留升级要求，关闭提醒、跳过联网或重启均不会解除 |

**已下载 v0.1.0 或 v0.1.1 的用户需要先更新一次。** v0.1.0 不会查更新，v0.1.1 只能提醒。v0.1.2 起才具备上述执行限制。

使用命令 `py -3.12 scripts/check_update.py --refresh` 可立即核验。`--disable-reminders` 只关闭可选提醒。`--disable-checks` 关闭联网检查后无法及时发现新版本。相应恢复选项为 `--enable-reminders`、`--enable-checks`。已知的强制更新仍有效。

**从 v0.1.2 起，可以直接告诉 AI “把 zotero-word-citations 更新到官方最新正式版，保留旧版备份。”** 仅询问有没有新版时只查版本。明确要求升级后，AI 会运行内置更新器，核验正式版和 SHA-256，备份旧目录，切换到新版并启动新进程自检。切换失败时会尝试自动恢复，异常中断后可以离线恢复。任务进行中不会强行替换文件。

更新成功后，请在新会话中核对加载版本。旧版和本地改动保存在与 `skills` 同级的 `.zotero-word-citations-updates` 目录，不自动删除，也不会合并回新版。不会修改论文、Zotero 文库、授权或工作记录。详见 [更新与恢复步骤](references/update-policy.md#ai-assisted-updates)。

## 注意事项

本项目为 AI 辅助工具，而非适用于所有论文的一键全自动转换程序。复杂文档和存在歧义的引用可能需要进一步确认，文献内容核查不能替代科研人员的专业判断。

本次新增跨系列强制升级、补丁说明、离线提示和命令入口拦截的模拟测试。未重新执行真实 Word 或 Zotero 写入。测试范围与历史案例见 [验证记录](references/validation.md)。

处理过程中产生的文件默认保留在论文所在目录下，可能包含私人论文和文献库信息，请勿直接公开。

本项目采用 [MIT License](LICENSE)，第三方代码及样式许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
