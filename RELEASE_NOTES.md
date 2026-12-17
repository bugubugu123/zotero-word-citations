# v0.1.2 — 2026-12-17

- 同一系列的补丁更新会列出适用的具体改动，可继续任务。显示后不重复提醒同一版本。 / Patch notices show relevant changes once and allow work to continue.
- 跨系列正式版需要升级。已确认有跨系列新版时，关闭提醒、跳过联网或断网均不会解除要求。 / A confirmed newer major or minor series requires an upgrade, even when offline or notifications are muted.
- 无法核实版本且没有已知的强制更新时，突出显示“当前版本未经确认”并继续。 / Without a known mandatory upgrade, an unavailable version check shows a warning and allows work.
- 新增 AI 自动更新执行模块。用户确认后自动下载并核验官方附件、完整备份、替换目录，在新进程内自检。切换失败时尝试自动回滚，中断可离线恢复。 / On request, the installer verifies official assets, backs up the old folder, replaces it, checks startup and attempts rollback on failure. Interrupted upgrades support offline recovery.
- v0.1.0 和 v0.1.1 用户需要先完整安装本版一次。之后可以直接请 AI 更新。不会后台安装，也不会自动删除旧版备份。 / Install this bridge release once to enable future AI-assisted updates. No background installation or automatic backup deletion.

---

# v0.1.1 — 2026-12-04

少一点重复操作，多一点时间思考。 / Less time managing references. More time doing research.

- 完善首次安装与可选预授权说明：预授权零文库写入，明确单次 Allow、Always Allow、状态检查与撤销边界。新增可选设置回执、明确重新申请入口、异常状态及恢复提示。 / Clarified first-use preauthorization with zero library changes, one-time versus remembered grants, cache-only status and local forgetting. Added optional setup receipts, explicit renewal, failure states and recovery guidance.
- 保留 Windows 凭据管理器缓存、授权后复核、最多一次失效恢复和相同计划的回读恢复；区分通信权限、写入授权与界面操作权限。授权选项仍由用户决定并点击。 / Preserved secure Windows caching, post-grant rechecks, bounded renewal and same-plan readback recovery. Communication, write and UI permissions remain separate; users choose and click grants.
- 新增标准库版本检测：仅正式 Releases、数字版本比较、24 小时缓存、失败不阻断、手动刷新、跳过、关闭选项，以及提醒展示后的去重记录。 / Added standard-library release checks: stable Releases only, numeric comparison, 24-hour cache, nonblocking failures, manual refresh, skip/disable controls and acknowledged-notice suppression.
- 增加完整文件夹升级、校验与回滚指引；ZIP 安装不自动更新，v0.1.0 用户需先手动升级一次。 / Added full-folder upgrade, checksum and rollback guidance; ZIP installs do not auto-update and v0.1.0 users need one manual upgrade.
- 同步中英文 README，更新双语授权图，保留功能总览图；增加正式版本、发行附件下载量、MIT、Windows 和测试徽章。下载次数不是用户人数，不增加追踪代码。 / Updated bilingual READMEs and the authorization diagram while retaining the overview. Added release, asset-download, MIT, Windows and test badges. Downloads are not user counts; no tracking code was added.
- GitHub Actions 升级至 checkout v7.0.1、setup-python v7.1.0（Node 24），保留测试成功后发行的机制及历史发行保护。 / Updated Actions to checkout v7.0.1 and setup-python v7.1.0 (Node 24), retaining test-gated publication and historical-release protection.
- 204 项本地自动测试通过，比 v0.1.0 新增 48 项（授权 19、版本检测 29）；独立测试安装包清单、校验、解压、完整替换与回滚。 / 204 local automated tests pass: 48 more than v0.1.0 (19 authorization, 29 release checks). Separate distribution checks cover manifest, checksum, extraction, complete replacement and rollback.

本轮真实 GitHub API 只读检查成功；当前 Zotero 本地接口不可达，未执行真实授权弹窗或 Word/Zotero 写入验收。既有原生案例不计为本轮重测。 / Live read-only GitHub API access succeeded. Zotero's local endpoint was unavailable, so no live authorization dialog or Word/Zotero write acceptance was performed this round. Historical native cases were not rerun.

尚未实现：自动下载安装、自行替换代码、后台更新服务、AI 代点授权、多平台安全凭据缓存、通用全文任务自动恢复。状态检查不保证缓存授权仍被服务器接受。 / Not implemented: automatic installation, self-replacement, background updating, AI grant clicks, cross-platform persistent credentials or general whole-document automatic recovery. Cache presence does not prove server acceptance.

See [validation](https://github.com/bugubugu123/zotero-word-citations/blob/v0.1.1/references/validation.md), [authorization](https://github.com/bugubugu123/zotero-word-citations/blob/v0.1.1/references/authorization.md) and [update policy](https://github.com/bugubugu123/zotero-word-citations/blob/v0.1.1/references/update-policy.md). Original code is MIT; bundled CSL assets retain their separate license.

---

# v0.1.0 — 2026-12-03

首个公开版本 / First public version.

- 原生 Zotero Word 引用、题录补全、蓝色文末跳转及证据辅助核查。 / Native citation workflows, metadata completion, bibliography navigation and evidence-assisted review.
- 默认 GB/T 7714—2025；明确区分身份核对与科学支持判断。 / GB/T 7714—2025 defaults, with identity matching separated from claim support.
- 重号/缺项诊断、红字黄高亮、原稿保护和授权写入回读。 / Duplicate/missing-reference diagnostics, red/yellow marks, source protection and authorized write/readback.
- 本机 156 项自动测试通过；真实和合成测试范围见中英文 README。 / 156 automated tests pass locally; real/synthetic acceptance boundaries are described in both READMEs.
- 旧版 DOC、表格内混合托管引用的成功案例包含任务专用适配，不宣称通用一键覆盖。 / Legacy DOC and mixed managed table cases used task-specific adaptation, not a general one-click route.

仅分发代码、说明、合成测试和经许可的样式；不含私人稿件、真实文库快照、授权密钥或运行材料。 / Distribution excludes private manuscripts, real library snapshots, authorization secrets and run artifacts.

License: original project MIT; bundled CSL styles CC BY-SA 3.0. See THIRD_PARTY_NOTICES.md.
