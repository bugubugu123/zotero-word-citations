# Commands and mapping

All commands are relative to this skill directory. Resolve Python using the available runtime. Helpers write fresh output paths and refuse in-place overwrites. JSON is UTF-8. A blocking result means no renumbered candidate should be committed. A clearly labeled diagnostic marked copy may still be delivered after its own save/reopen and visual checks.

Before a new task, run `python scripts/check_update.py --task`. Read the JSON even on exit 3. A confirmed newer major/minor series stops work. A patch with `should_notify` needs a short, concrete summary and link, followed by `--mark-notified <version>` only after the notice is shown. Display a nonempty `warning` prominently and continue only when `continue_task` is true. Keep upgrade assistance, status, help and credential removal available. For a deliberate offline task use `--skip` and scope `ZWC_SKIP_NETWORK=1` to its helper processes. See [update-policy.md](update-policy.md) for network preferences, full-folder updates and rollback.

For skill maintenance, see [AI-assisted updates](update-policy.md#ai-assisted-updates). Run `python -B skills/zotero-word-citations/scripts/update_skill.py` from the parent of `skills` to preview. With the user's approval add `--apply <verified-version>`. Only interruption recovery uses `--recover`. On exit 4 stop the affected work until the directory is available. The installer replaces only its own skill installation and retains the previous folder.

First initialize [manuscript-adjacent paths](run-files.md) with `python scripts/run_workspace.py --source <absolute-manuscript.docx>`. Resolve every example `work/...` below to that run directory; the example does not prescribe the shell CWD. The default delivery is the editing copy beside the original. See [problem-routing.md](problem-routing.md) when a plan reports conflicts; duplicate bibliography numbers now produce a reviewable inventory, while conversion remains blocked.

Process names are `<manuscript>_<current YYYYMMDD>_<ever-increasing sequence>`; the date updates on each run and the sequence does not reset the next day. Pass `--date` using the user's current local date if needed. For every localized blocking citation/reference error, use [red text and yellow highlight](error-marking.md), continue the supported-document scan, and collect all unresolved locations before pausing global renumbering. The [conflict module](conflict-resolution.md) validates preliminary web-content identity decisions and generates a common marking plan:

```powershell
python -B scripts/conflict_review.py --packet work/packet-with-evidence.json --decisions work/identity-decisions.json --output work/identity-report.json --mark-plan work/error-mark-plan.json
python -B scripts/error_marks.py --plan work/error-mark-plan.json --output work/diagnostic-marked.docx --report work/error-marks.json
```

The conflict command returns 2 with saved reports when decisions remain pending/unresolved. The agent should continue collecting evidence/marking diagnostics, not retry renumbering. A marking success does not clear blockers. Other helpers' `BLOCKED` exceptions trigger the same localized marking policy where source ranges can be identified; the helpers do not all perform marking automatically. Global environment/access errors with no citation locations go in the report without coloring unrelated references.

For claim/source support, suspected wrong citations and evidence-based read-only review, use [content-audit.md](content-audit.md). The content-review commands are separate from insertion and do not change Word or Zotero. Their validation errors currently raise `Blocked` with a nonzero exit code rather than the migration CLI's exit-code-2 wrapper.

## Select the bibliography style

Apply [style-policy.md](style-policy.md) before formatting: explicit user/journal requirements override; otherwise default to GB/T 7714—2025, selecting numeric or author-date from actual body citations. Run `python scripts/style_policy.py --source work/source.docx --output work/style.json`; include a reviewed `--plan` for static citations. Pass the returned ID explicitly to conversion and native Refresh. Bundled official CSL assets avoid repeated downloading. Audit-only and roundtrip-only jobs keep their current style.

## Read-only collection snapshot

```powershell
python scripts/citations.py snapshot --collection "论文参考文献" --output work/library.json
```

Requires a running Zotero Desktop with its local HTTP API available on port 23119. Duplicate collection names require the collection key. The snapshot covers top-level bibliographic items directly in that collection; it does not recursively include child collections or inspect PDF attachments. It stores no authentication token. Group libraries or a disabled local API need a connector-provided snapshot instead:

```json
{"items":[{"key":"ABCD1234","uri":"http://zotero.org/users/123/items/ABCD1234","csl":{"id":"http://zotero.org/users/123/items/ABCD1234","type":"article-journal","title":"Exact title","author":[{"family":"Smith","given":"A."}],"issued":{"date-parts":[[2024]]},"DOI":"10.1234/example"}}]}
```

For repeated write prompts, use `python scripts/local_auth.py status` or `authorize`. These do not modify library items. Remembered grants use Windows Credential Manager; setup, `forget`, unattended `--auth-mode cached`, and same-plan `--resume` are documented in [authorization.md](authorization.md). Read-only snapshots need no write grant.

Optional first-use setup: `python scripts/local_auth.py authorize --timeout 300 --report work/preauthorization.json`. The user decides and clicks the native grant. Ordinary Allow is discarded when this standalone command exits. `status` proves cache presence only; an explicit `authorize --renew` requests a fresh grant. Use a fresh setup receipt path, retain any failed receipt, and stop dependent writes on denial/timeout. Local communication, write authorization and Computer Use permission are distinct. This version does not automate the grant choices.

Use the real canonical URI, never a fabricated user/library ID. A Zotero key identifies a work; the numeric database ID is not a citation number.

## Plan

For authorized missing-record import or metadata correction, use the bundled [reviewed metadata workflow](metadata.md) before taking the final collection snapshot. It includes read-only planning, official Local API writes, and per-field readback. This does not automatically discover or verify bibliographic sources.

```powershell
python scripts/citations.py plan --source manuscript.docx --library work/library.json --config config.json --output work/plan.json
```

Example numeric config:

```json
{
  "input_mode": "numeric",
  "heading": "参考文献",
  "end_heading": "附录",
  "reference_overrides": {},
  "citation_aliases": {},
  "exclude_citations": [],
  "allow_drop_uncited_references": false
}
```

Omit `end_heading` only after confirming the bibliography ends at the next Word Heading paragraph or at the document end. `input_mode` accepts `auto`, `numeric`, `author-year`. Automatic mode is a candidate detector, not semantic proof.

- `reference_overrides`: original reference number as a string, or the entire reference paragraph text, to a confirmed Zotero key. Example `{"3":"ABCD1234"}`. This records a human/research decision and can override mismatched metadata; review it carefully.

  Number-based overrides are ignored when that bibliography number is duplicated: one key must not mask distinct works. Exact-entry matches remain separate from the still-unresolved per-occurrence identity choice. Inspect `structural_issues` and `candidate_references` using [problem-routing.md](problem-routing.md).
- `citation_aliases`: exact author-year citation text to an ordered key array. Example `{"(Smith, 2024a)":["ABCD1234"]}`. Author prose outside a narrative year field requires native repair if automatic recognition is insufficient.
- `exclude_citations`: exact text to preserve in an audit. Batch automatic-bibliography conversion blocks when exclusions exist. The explicit author-year [manual bibliography workflow](manual-bibliography.md) supports deferred groups; this is never a “skip and renumber anyway” option for numeric citations.
- `allow_drop_uncited_references`: set true only when the user has authorized removing truly uncited bibliography entries, after reviewing `comparison.uncited_reference_keys`. Otherwise native bibliography editing can retain explicitly uncited items.

Report fields:

- `occurrences`: static citation candidates and status, source positions, keys, reasons.
- `existing`: native fields already present; these are not detected again as static.
- `references`: source bibliography mapping and evidence.
- `comparison.library_not_in_native_fields`: no Zotero field for the work, even if static text mentions it.
- `comparison.library_not_matched_in_body`: neither native nor confidently matched static body citation; unresolved mentions can still exist.
- `comparison.uncited_reference_keys`: bibliography matches with no detected body use; inspect before deleting.

## Convert supported static documents

```powershell
python scripts/citations.py apply --plan work/plan.json --library work/library.json --output work/candidate.docx --style http://www.zotero.org/styles/ieee --locale zh-CN
```

`ieee` and `elsevier-harvard` remain examples for explicit requirements. With no explicit requirement, use `http://www.zotero.org/styles/china-national-standard-gb-t-7714-2025-numeric` or `http://www.zotero.org/styles/china-national-standard-gb-t-7714-2025-author-date` according to the resolver, with `--locale zh-CN`. The old 2015 style remains valid only when specifically requested; it is not the default.

The helper writes native citation fields with the old visible text as a temporary cache. The **next mandatory step is native Zotero Refresh**. On Windows, use the COM command below to execute it without Computer Use. It regenerates the bibliography and citation strings. `--bibliography preserve` is an explicit audit-only boundary in this version and will block conversion.

Empty header/note containers and headers/footers containing only PAGE fields are inspected and preserved. Authored note text, other fields, citations, drawings and wrapped content in these stories still block static conversion. For automatic bibliography numbering (including numbers inherited from paragraph styles), read actual Word `ListFormat.ListString` values and review their mapping; materialize those labels only in a working bibliography and disable its inherited list numbering before planning. Never infer old reference numbers from collection order.

```powershell
python scripts/word_native.py --source work/candidate.docx --output work/final.docx --report work/native.json --plan work/plan.json --links
```

This includes native Refresh, save/reopen, semantic verification, blue links, font defaults and a second Word roundtrip. Read [native-automation.md](native-automation.md) for Windows dependencies, reports, boundary options, style changes and no-change/timeout handling.

## Existing fields: style change

Prefer the native adapter's `--style` route or Document Preferences in Word. Offline candidate-only alternative:

```powershell
python scripts/citations.py style --source saved-native.docx --output work/restyled.docx --style http://www.zotero.org/styles/ieee --locale zh-CN
```

Only for documents with native citations and one managed bibliography after inventory. It preserves IDs and changes document preferences, not Zotero item metadata. Native Refresh is still required. It does not audit static exceptions by itself.

## Verify, link, audit

```powershell
python scripts/citations.py verify --plan work/plan.json --candidate work/candidate.docx --output work/verification.json
python scripts/links.py --source work/candidate.docx --output work/linked.docx --heading "参考文献" --end-heading "附录"
python scripts/citations.py audit --source work/linked.docx --output work/audit.json
```

`verify` compares item identities in document order and all visible prose outside converted citations/bibliography, including the appendix. It currently verifies static-source plans only. `audit` counts native fields, item occurrences, unique works, bibliography fields, owned hyperlink elements/fields and missing targets. Neither alone proves native Refresh; use the native adapter's execution/result receipt or observed native Word refresh. The adapter also verifies existing-native style changes without a static plan.

`links.py` also applies default Chinese 宋体 and Latin Times New Roman to native citation results and generated/matched bibliography text. This uses per-script Word font slots; it preserves sizes and emphasis and leaves ordinary manuscript text unchanged. Optional overrides: `--cjk-font "宋体" --latin-font "Times New Roman"`. Recheck these slots after a Word save and reapply after a later Zotero Refresh if needed.

After reopening/saving `linked.docx`, rerun verify/audit. If text, IDs, targets or counts changed unexpectedly, do not commit it. Link rebuilding only removes the helper's own `ZWC_` bookmarks/links; it does not remove arbitrary user hyperlinks.
