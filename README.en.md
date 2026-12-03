# Zotero Word Citations

English | [中文](README.md)

**AI-assisted Zotero citation management and verification for academic writing in Microsoft Word.**

Zotero Word Citations is a skill for Codex and other AI agents supporting `SKILL.md`. It connects Word manuscripts with Zotero libraries to streamline reference management, native citation insertion, citation formatting, and citation verification.

The skill is designed to run locally in the background, minimizing interference with the user's mouse, keyboard, and other desktop activities. Computer Use is not required for the standard workflow.

**v0.1.0 | Windows first | MIT License**

## Key Features

- **Reference management:** Match references by DOI, title, author, and year; complete missing metadata and add records to a selected Zotero collection after duplicate checks.
- **Native citations:** Convert supported plain-text citations into editable and refreshable Zotero citation fields.
- **Citation formatting:** Apply user-specified or journal-specific citation styles, with GB/T 7714–2025 as the default.
- **Bibliography navigation:** Create blue internal hyperlinks from in-text citations to bibliography entries and apply consistent fonts.
- **Citation verification:** Identify mismatched, duplicate, or missing references and review whether cited sources support manuscript claims using available abstracts or full texts.
- **Manuscript protection:** Preserve the original document by default and mark unresolved references in red with yellow highlighting.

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

If Computer Use-assisted authorization is enabled in a future version, it must require explicit user permission and a specified authorization choice.

Users who frequently use the skill may choose Always Allow according to their security preferences to reduce repeated authorization prompts.

See [Authorization and Recovery](references/authorization.md) for details.

## Installation and Usage

1. Download the repository and place the complete `zotero-word-citations` folder in your agent's skills directory.
2. Install the required dependencies:

   `py -3.12 -m pip install -r requirements-windows.txt`

3. For optional local PDF extraction and citation content review, install:

   `py -3.12 -m pip install -r requirements-content-audit.txt`

Once installed, the skill can be invoked through natural-language requests.

**Example prompt:**

> Use $zotero-word-citations to organize the references in this Word manuscript, complete missing Zotero records, convert manually typed citations into native Zotero fields, apply GB/T 7714–2025, and flag potentially incorrect citations.

Individual features can also be used independently, including metadata completion, citation style changes, bibliography linking, and read-only citation verification.

## Notes and Limitations

This project provides an agent-assisted workflow rather than a universal, unattended manuscript converter. Complex documents and ambiguous references may require additional review. Evidence-assisted citation verification does not replace expert academic judgment.

The current release has passed 156 local automated tests and has been evaluated using real Word manuscripts. See [Validation](references/validation.md) for detailed results and coverage boundaries.

Intermediate files are retained beside the manuscript by default and may contain private manuscript or library information.

Released under the [MIT License](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party licensing information.

![Skill Overview](assets/skill-overview.png)

![Zotero Authorization](assets/zotero-authorization.png)
