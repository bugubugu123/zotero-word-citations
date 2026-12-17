# Zotero Word Citations

[![Latest stable release](https://img.shields.io/github/v/release/bugubugu123/zotero-word-citations?label=Latest%20release)](https://github.com/bugubugu123/zotero-word-citations/releases/latest)
[![Total release asset downloads](https://img.shields.io/github/downloads/bugubugu123/zotero-word-citations/total?label=Release%20asset%20downloads)](https://github.com/bugubugu123/zotero-word-citations/releases)
[![License](https://img.shields.io/github/license/bugubugu123/zotero-word-citations)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D4)](#requirements)
[![Tests](https://github.com/bugubugu123/zotero-word-citations/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/bugubugu123/zotero-word-citations/actions/workflows/tests.yml)

The download badge counts all release asset downloads, including installation ZIPs and checksum files. It is not a ZIP-only count, installation count, unique-user count or active-user count. Badges use public statistics; no user-tracking code is added.

English | [中文](README.md)

**AI-assisted Zotero citation management and verification for academic writing in Microsoft Word.**

Less time managing references. More time doing research.

Zotero Word Citations is a skill for Codex and other AI agents supporting `SKILL.md`. It connects Word manuscripts with Zotero libraries to streamline reference management, native citation insertion, citation formatting, and citation verification.

The skill is designed to run locally in the background, minimizing interference with the user's mouse, keyboard, and other desktop activities. Computer Use is not required for the standard workflow.

**v0.1.2 | Windows first | MIT License**

## Key Features

- **Reference management:** Match references by DOI, title, author, and year; complete missing metadata and add records to a selected Zotero collection after duplicate checks.
- **Native citations:** Convert supported plain-text citations into editable and refreshable Zotero citation fields.
- **Citation formatting:** Apply user-specified or journal-specific citation styles, with GB/T 7714–2025 as the default.
- **Bibliography navigation:** Create blue internal hyperlinks from in-text citations to bibliography entries and apply consistent fonts.
- **Citation verification:** Identify mismatched, duplicate, or missing references and review whether cited sources support manuscript claims using available abstracts or full texts.
- **Manuscript protection:** Preserve the original document by default and mark unresolved references in red with yellow highlighting.

![Skill Overview](assets/skill-overview.png)

## Requirements

- Windows
- Microsoft Word Desktop
- Zotero Desktop 10 or later
- Zotero Word add-in
- Python 3.10+ (Python 3.12 recommended)
- An AI agent supporting `SKILL.md`, such as Codex

## Zotero Setup

### 1. Enable the Local API

In Zotero, navigate to:

**Settings → Advanced**

Enable:

**Allow other applications on this computer to communicate with Zotero**

Keep Zotero Desktop running while using the skill. A Zotero web API key is not required.

### 2. Check the Word Add-in

Ensure that the Zotero Word add-in is installed and that the Zotero tab in Microsoft Word works correctly.

### 3. First-Time Write Authorization

When the agent first attempts to create or modify Zotero library records without an existing valid authorization, Zotero displays a permission dialog with three options:

- **Allow:** Authorize the current write request.
- **Always Allow:** Grant reusable authorization for future tasks.
- **Deny:** Reject the write request.

The skill uses local APIs and programmatic interfaces to minimize interference with the user's desktop. It does not control the mouse or keyboard during the standard workflow.

Library writes pause until authorization is granted. In the current release, the user must confirm the permission dialog manually. If authorization times out, the write operation stops.

Users can preauthorize Zotero writes before first use. After selecting Always Allow, the skill can reuse a valid grant in later tasks and reduce repeated prompts. Routine work does not need Computer Use; users decide authorization choices themselves.

The communication setting enables localhost access; a Zotero grant permits library writes; Computer Use permission permits host UI operations. None substitutes for the others. With explicit user permission and host support, Computer Use may assist complex Word repairs, window location or visual checks. This version does not click Zotero authorization choices.

See [Authorization and Recovery](references/authorization.md) for details.

![Zotero Authorization](assets/zotero-authorization.png)

## Installation and Usage

1. Download the versioned ZIP from the [latest stable release](https://github.com/bugubugu123/zotero-word-citations/releases/latest) and place its complete `zotero-word-citations` folder in your agent's skills directory.
2. Install the required dependencies:

   `py -3.12 -m pip install -r requirements-windows.txt`

3. For optional local PDF extraction and citation content review, install:

   `py -3.12 -m pip install -r requirements-content-audit.txt`

4. **Optional initialization:** With Zotero running and communication enabled, run from the skill folder:

   `py -3.12 scripts/local_auth.py authorize`

   This only requests authorization: it creates no test items and changes no existing records. Choose Allow, Always Allow or Deny yourself. Ordinary Allow is not saved by this standalone command and cannot be reused after it exits. Future reuse requires an explicit Always Allow grant and successful secure storage.

   `py -3.12 scripts/local_auth.py status` checks local cache presence, not whether Zotero still accepts the grant. `py -3.12 scripts/local_auth.py forget` removes this skill's local credential only; it does not revoke Zotero's server-side grant.

   The default wait is 300 seconds. Denial, failure or timeout stops the relevant writes and retains task receipts. Optional `--report` saves a standalone setup receipt; see [Authorization and Recovery](references/authorization.md).

Once installed, the skill can be invoked through natural-language requests.

**Example prompt:**

> Use $zotero-word-citations to organize the references in this Word manuscript, complete missing Zotero records, convert manually typed citations into native Zotero fields, apply GB/T 7714–2025, and flag potentially incorrect citations.

Individual features can also be used independently, including metadata completion, citation style changes, bibliography linking, and read-only citation verification.

## Version Checks, Updates and Rollback

Each new task checks the [latest stable Release](https://github.com/bugubugu123/zotero-word-citations/releases/latest) when enabled. Later CLI steps normally use a 24-hour cache. Changes to main alone do not trigger notifications.

| Scenario | Result |
|---|---|
| v0.1.1 to v0.1.2 | Optional patch. See relevant changes once and continue working. |
| v0.1.x to v0.2.0 or v0.2.3, or v0.x to v1.0.0 | A confirmed newer series stops tasks until a supported version has been installed and loaded. |
| Offline with no known requirement | A prominent **Version unverified** warning appears. You may continue. |
| Offline after a required upgrade was confirmed | The requirement persists across restarts, skipped checks and muted reminders. |

**Install v0.1.2 or later once to enable these rules.** v0.1.0 has no checker and v0.1.1 can only notify.

Use `py -3.12 scripts/check_update.py --refresh` for an immediate check. `--disable-reminders` mutes optional patch notices and `--disable-checks` prevents automatic discovery of new releases. Restore them with `--enable-reminders` and `--enable-checks`. Known requirements remain in effect.

**Starting with v0.1.2, ask your agent to “Update zotero-word-citations to the latest stable release and keep my backup.”** A version inquiry only previews the release. After an explicit upgrade request, the bundled installer verifies the official release and SHA-256, backs up the complete installation, switches folders and checks startup in a fresh process. It refuses to replace an active helper, attempts automatic rollback on failure and supports offline recovery after an interruption.

Verify the loaded version in a new session. The previous folder, including local edits, stays in `.zotero-word-citations-updates` beside `skills`. No automatic deletion or merging. Manuscripts, Zotero libraries, stored grants and task records stay intact. See [AI-assisted updates](references/update-policy.md#ai-assisted-updates).

## Notes and Limitations

This project provides an agent-assisted workflow rather than a universal, unattended manuscript converter. Complex documents and ambiguous references may require additional review. Evidence-assisted citation verification does not replace expert academic judgment.

Tests cover required upgrades, optional patch details, unavailable version checks and guarded command entry points. This round did not repeat live Word or Zotero writes. See [Validation](references/validation.md) for the scope and previous native cases.

Intermediate files are retained beside the manuscript by default and may contain private manuscript or library information.

Released under the [MIT License](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party licensing information.
