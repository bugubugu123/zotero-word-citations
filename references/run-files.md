# Manuscript-adjacent working files

Default for insertion, repair and style jobs: preserve the original and edit a copy. Both the delivery copy and a dedicated process directory live beside the original, not under the installed skill or the shell's current directory. This applies to new jobs; an explicit filename/directory or same-file instruction for the current manuscript takes precedence. A same-file choice for an earlier paper is not a permanent preference for future papers.

For `D:/论文/稿件.docx`, initialize:

```powershell
python -B scripts/run_workspace.py --source "D:/论文/稿件.docx" --date 20261203
```

It creates paths such as:

```text
D:/论文/
  稿件.docx                                 original, unchanged
  稿件_20261203_1_引用副本.docx             editing/delivery copy
  稿件_20261203_1/                          process directory
    run.json                               path manifest and source hash
    source.docx                            immutable saved-input snapshot
    library.json, plan.json                 later collection snapshot and mapping
    candidate.docx, verified.docx           later conversion/verified outputs
    native.json, report.md                  later receipts and user report
```

Name the process directory `<original manuscript stem>_<YYYYMMDD>_<sequence>`. Use the current date in the user's timezone, passing `--date` when it differs from the host clock. Sequence numbers increase for the same source path across days: `博士项目_20261203_2` is followed on the next day by `博士项目_20261204_3`, never `_1`. The source-adjacent `.zotero-run-index` stores the last reserved number under a source-path hash, including when the output directory changes or old runs are removed. Keep this small state directory when cleaning up. A failed reservation may leave a gap; never reuse a number. The lock protects concurrent initializers; a stale lock requires inspection, not blind removal. Renaming/moving the source is a new identity unless the agent explicitly migrates its reviewed history; do not strip copy-name suffixes heuristically.

Only the manifest, input snapshot and initial editing copy are created by initialization; other paths are reserved, not promises that conversion passed. Use `--audit-only` for a strictly read-only review, or `--directory` for a user-specified different existing directory. When diagnostic marking is requested, create an editing/diagnostic copy even if no renumbering succeeds. No existing file is overwritten and the manuscript stem is not silently truncated. A long/unwritable path or unstable input stops visibly; agree a shorter/alternative path if necessary.

Before initialization, identify the correct saved Word document. The helper is disk-only and cannot see unsaved Word edits. Use an available native connector/COM check to reconcile the live saved state; do not discard unsaved edits. Keep `source.docx` unchanged as the planning anchor. Accept revisions only in a further working copy when authorized, then make a fresh plan for that baseline.

All task-generated data belongs in the run directory: API snapshots, research pages and evidence, plans, diffs, authorization receipts **without secrets**, logs, previews, page images and `.zwc-run-*` native working directories. Give `word_native.py` an output inside this directory so its temporary native directory is created there. Low-level CLIs still require explicit paths; the entrypoint agent uses `run.json` to supply them. This is path initialization, not a new end-to-end scheduler. Reuse an existing run only after checking its source and evidence dependencies, not simply because filenames match.

Invoke Python helpers with `-B` (or `PYTHONDONTWRITEBYTECODE=1`) so these jobs do not create bytecode caches in the installed skill. OS/native application caches and existing runtime dependencies are outside the task artifact convention.

Publish only after native Refresh, identity/prose/font/link checks and visual QA pass. Close the intended editing copy if it is open; require no new unsaved edits and verify its disk hash still equals the initial copy or last recorded authorized state. Verify the original source has not changed during the run. Replace the editing copy with `verified.docx` atomically and reopen that copy. On drift, stop publication and rebase; do not overwrite the user's newer work. For an explicitly requested same-file edit, perform these checks against the original instead. A candidate or failed run is never the finished deliverable.

Final response links to the delivery file and report and identifies unresolved items. Do not delete run evidence automatically or package private manuscripts/reports into the skill ZIP. Native applications may maintain their own OS caches; this convention covers files generated or directed by the skill.
