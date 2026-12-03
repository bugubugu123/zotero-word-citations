# Native Word automation without Computer Use

Use this route for a saved supported main-body DOCX with native Zotero fields and one managed bibliography. An explicit `--manual-bibliography` route supports author-year fields with a preserved plain reference list; read [manual-bibliography.md](manual-bibliography.md) first. It calls Word COM directly; it does not drive the ribbon, simulate typing, install macros or require a Word MCP server. Zotero Desktop and its Word add-in remain necessary. The adapter changes document CSL preferences, not library metadata or Zotero's global quick-copy settings.

## Runtime

Use the available bundled Python. Install `requirements-windows.txt` in a suitable Python environment if `pythoncom`/`win32com` are unavailable. A local dependency directory is also supported:

```powershell
python -m pip install --target work/windows-deps pywin32
python scripts/word_native.py --source work/candidate.docx --output work/final.docx --report work/native.json --com-deps work/windows-deps --links --plan work/plan.json
```

`--com-deps` uses `site.addsitedir`, including pywin32's normal `.pth` initialization; setting PYTHONPATH alone is insufficient for some target installs. Do not modify Word macro security, trusted locations, Office registry settings or Zotero preferences to make an automation test pass. A missing add-in is a setup issue to report.

## Commands

After `citations.py apply`, run:

```powershell
python scripts/word_native.py --source work/candidate.docx --output work/final.docx --report work/native.json --plan work/plan.json --links --pdf
```

The source plan supplies bibliography boundaries unless explicitly overridden. Without a plan, provide the inspected heading/end heading, for example `--heading "参考文献" --end-heading "附录"`. Boundaries are checked before Word starts. `--pdf` exports the final linked result to `preview.pdf` in the reported working directory for visual review.

For an already-native document, change CSL and rebuild links:

```powershell
python scripts/word_native.py --source saved-native.docx --output work/restyled.docx --report work/restyled.json --style http://www.zotero.org/styles/elsevier-harvard --locale en-US --links --heading "参考文献" --end-heading "附录"
```

Choose the URI using [style-policy.md](style-policy.md): explicit requirements win; otherwise infer the 2025 GB/T numeric/author-date variant from body citations. Always pass that resolved `--style` for a formatting job. The low-level helper retains existing preferences if the flag is absent, which is useful for roundtrip validation but does not implement the workflow default. The helper preserves citationIDs and library URIs rather than deleting/reinserting working fields. Native identity/prose verification works without a static source plan. Changing the style does not expand supported document structures.

To check a previously refreshed/linked copy through Word without another Zotero refresh:

```powershell
python scripts/word_native.py --mode roundtrip --source linked.docx --output work/roundtrip.docx --report work/roundtrip.json
```

Roundtrip mode proves Word save/reopen integrity only, not Zotero refresh. Use `--links` to rebuild and verify fonts/links as well. `--follow-links` additionally follows representative first/middle/last owned internal links in the reopened Word copy and verifies the resulting selection against each bookmark. It requires `--links`. Never use roundtrip mode to relabel an unrefreshed candidate as accepted.

## Completion and preservation checks

1. Refuse source/output/report path collisions, existing outputs/reports and Word owner files. Read only the saved source; never save or close another live document implicitly.
2. Copy into a unique `.zwc-run-*` directory. Record source SHA-256. If requested, change CSL preferences only in this copy.
3. Start a separate COM worker and Word instance. Verify its window PID did not exist before creation. Quit only that owned Word instance. No global process cleanup and no active-document guessing.
4. Confirm the installed `Zotero.dotm` template, activate the exact working path, invoke only an allowlisted installed Zotero Refresh command. Do not automatically retry if a COM result is ambiguous.
5. Poll actual citation/bibliography results until their displayed text has changed and all results are populated and stable for four seconds. Read-only retries handle transient collection-member/busy errors during Zotero's asynchronous field replacements and reset the quiet interval; they never reissue Refresh. Then save and reopen read-only, requiring the same field/results/preferences snapshot.
6. Independently inspect the saved DOCX: citationID sequence, per-cluster URI/locator semantics, target style, noncitation prose and appendix. Compare to the static plan when provided.
7. With `--links`, apply blue links and 宋体/Times New Roman, then repeat Word save/reopen without Refresh. Check exact result text, four font slots, blue citation text, every owned link's text/target and target bibliography paragraph, and missing bookmarks.
8. Recheck the source hash and publish only a new output path. Keep JSON receipts and intermediate files for diagnosis. The adapter does not replace the user's original; the skill's existing final-commit procedure applies when same-file delivery is requested.

`status=pass` is bounded acceptance based on native execution plus observed saved results, not a formal Zotero completion-event API. An already-current document can refresh without visible changes; this helper deliberately reports that case as **unproven**, rather than treating a changed ZIP hash or delay as success. Inspect such a case natively; do not fabricate a result change or discard the check.

## Visual QA without another skill

Use the bundled `--pdf` option to export the final Word result for inspection. Review its pages with an available PDF/image viewer or renderer; no document-processing skill is required. PDF export alone is not visual verification. If the host cannot view the exported pages or inspect Word visually, report layout QA as incomplete instead of claiming it passed.

Check all changed citation/bibliography pages for clipped text, unexpected blank pages, broken paragraphs, font substitution and misplaced reference targets. Inspect the full final document for a manuscript deliverable because bibliography length and page breaks can move later content. Compare suspicious layout changes against a source preview before attributing them to this operation. Check the actual saved font slots and semantic link targets with the bundled scripts as well; an attractive PDF does not prove native field or link integrity. Follow representative links through the bundled `--follow-links` option when required by the entrypoint. Keep previews and receipts in the job's working directory, outside the installed skill.

## Failures and scope

The default worker limit is 120 seconds. `--timeout` bounds startup, COM calls, wait and cleanup; a modal dialog cannot block the controller forever. If the worker times out, no final output is published. The isolated Word process may remain open, and its PID/receipt is reported for recovery. Do not kill unrelated Word instances or blindly retry while the previous operation remains unresolved.

Tracked changes, EndNote mixtures and Zotero fields outside the main body are blocked. Manual exceptions require the explicit reviewed author-year route; supported mixed numeric preparation has its own [reviewed route](mixed-numeric.md). Font/link mapping can also stop on unsupported bibliography layouts. A failure preserves the original and retains a diagnostic working copy; it does not establish delivery readiness.

For sample link following, Word may normalize a point bookmark at the start of a bibliography field result to that field's opening control. The adapter accepts only that exact result-start/control-start pair in the same document, in addition to exact bookmark positions. Other positions and another document remain failures. XML target identity and saved link signatures are checked independently.

For a short Chinese title the linker requires at least six Chinese characters, matching first author and year, and exactly one target. Conflicting nonempty DOIs block a match.

With explicit user permission and host support, Computer Use can assist window location, interactive Add/Edit Citation repairs or visual investigation. It is not a dependency of the validated supported COM path. The user decides and clicks Zotero write authorization options; Computer Use permission does not grant library write permission. This release does not automate those authorization clicks.
