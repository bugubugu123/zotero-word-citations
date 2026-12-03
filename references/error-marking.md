# Unified blocking-error presentation

For every blocking problem that can be located at a citation/reference, use **red text `FF0000` plus Word yellow text highlight**. This means “requires resolution”, not necessarily “proven wrong”. Do not use red alone, yellow paragraph shading, comments alone or a silent log as a substitute for the requested mark.

| Error class | Body target | Bibliography target |
|---|---|---|
| `E_DUPLICATE_LABEL_UNRESOLVED` | Each unresolved occurrence, not every identical numeral automatically | All still-plausible same-label entries |
| `E_REFERENCE_MISSING` | Citation with no corresponding entry | None; explicitly report the missing entry, do not fabricate one |
| `E_IDENTITY_CONFLICT` | Each affected identity/DOI/version mismatch | Known conflicting candidate entries |
| `E_CONTENT_INSUFFICIENT` / `E_EVIDENCE_UNAVAILABLE` | Locations whose intended source cannot be decided from available evidence | Corresponding candidate entries; “unavailable” is not “wrong” |
| `E_BIBLIOGRAPHY_CONFLICT` | Known affected occurrences, if any | Duplicated/conflicting entries even if no body location is known |
| `E_SCOPE_UNSUPPORTED` / `E_MARKING_INCOMPLETE` | Native inspection/formatting at known ranges | Known affected entries; otherwise report exact inaccessible scope |
| Native refresh/link verification failure | Mark only a known defective citation/target, on the diagnostic copy | Only the identified defective target |
| Environment, authorization or file-access failure without citation locations | No arbitrary marking | No blanket marking of valid references; retain error report and pause |

Mark the visible citation group (including brackets), leaving neighboring prose untouched. For a grouped/ compressed citation, mark the whole group if an internal unresolved item cannot be singled out without changing the display; list the exact troublesome item in the report. Mark the full affected bibliography entry, preserving text, numbering and Zotero codes. If a candidate entry participates in one resolved and one unresolved location, keep that entry marked while the latter is unresolved. Normal citation blue is lower priority while blocked. Do not mark all other uses of the number when they are already verified.

`error_marks.py` accepts a reviewed schema-1 plan with `source`, `source_sha256`, and `marks`. Each mark has zero-based XML `paragraph`, `start`/`end` text offsets, exact `text`, `role: citation|reference`, `error_code` and `reason`. The conflict module generates this plan; other error routes use the same schema. It works on a saved copy, refuses drift/overwrites, splits supported text runs as needed, and checks that all visible text and field codes remain identical. It never unlinks Zotero fields.

Complex runs, tracked-change ranges, automatic numbering glyphs and extra-story citations may need native Word range formatting. The helper reports incomplete marks instead of forcing a destructive edit. Follow it with native save/reopen and visual verification when delivering a diagnostic Word copy; XML validation is not that check. Do not run blue-link formatting or Zotero Refresh over unresolved marks, as they may remove/override them. Diagnostic output is labeled blocked, never delivered as successfully renumbered.

Preserve the clean snapshot and mark plan/receipt, including exact positions and source hash. On resolution, regenerate from the unchanged unmarked baseline and apply only remaining error marks, or rebase on user edits and restore only owned marks. Never clear all red/yellow formatting globally. Final acceptance requires no unresolved locations, no incomplete scan/marks and a fresh native citation/link verification. Pure read-only audits leave the source intact; when annotation is requested or part of repair, create a diagnostic copy under the normal path policy.
