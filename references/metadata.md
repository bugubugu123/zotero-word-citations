# Reviewed metadata completion and import

Use `scripts/library_metadata.py` only for manuscript-related records and fields the user has authorized creating or correcting. Source lookup and identity decisions are agent work; the helper does not search the web. It uses Zotero 10's official Local API, not another skill, a custom bridge, direct SQLite writes or arbitrary JavaScript.

## Inspect, research, plan

1. Read the intended collection and full accessible user-library snapshot. Match both DOI and exact normalized title; a title match with an empty DOI can be the existing record to complete. Different populated DOIs, versions or multiple candidates need review. Collection absence does not establish library absence. PDFs are optional for citations.
2. Inspect primary publication metadata or original front matter where possible. Crossref can contain parsing errors: a qualification such as `Hon. D. Eng.` may have been imported as an author. Prefer the original author list when sources disagree. Distinguish online-first date from the issue date used by the bibliography; DOI strings do not establish the publication year.
3. Preserve original-language metadata when supplying verified English author spellings/initials for an English manuscript. Do not invent full given names. Retain replaced source values in the job's before-snapshot and explanatory Extra field where appropriate. Explicitly describe source limitations.
4. For standards, query local item types and fields. Current tested Zotero 10 supports `standard` with number, organization, edition, date, publisher and place. The missing ability to import from a website is not an inability to create a citable item. Record the exact edition cited, including whether amendments were incorporated; a later reprint can show original release metadata without being the original edition's full text. No DOI is required.
5. Create a concrete reviewed plan with before-values, expected local versions, source URLs and explicit keys. Respect the existing task authorization; do not ask again merely because execution is divided into subfunctions. Present meaningful identity/version conflicts to the user.

## Plan schema

The plan has `schema: 1`, `reviewed: true`, the live `server_id`, and 1-50 `operations`. Each operation contains:

- `action`: `create` or `update`.
- `key`: a unique valid eight-character Zotero key. Generate a fresh key for a creation and check that it is absent. Retain the key in the plan for readback and recovery.
- `data`: exact metadata changes. A creation includes `itemType` and `title`. An update cannot change item type.
- `sources`: nonempty source references supporting the changes, distinguishing manuscript-provided data from independent verification.
- Updates additionally require `expected_version` and `before`, covering exactly the changed fields. Use `""` for a missing field.
- Optional `add_collections`: collection keys to add, preserving current membership. No removals, deletions, merges, PDF changes or arbitrary tag edits are supported.

New item types supported by this narrow client are journalArticle, standard, book, report, thesis, conferencePaper and dataset. Live Zotero schema/creator checks still apply. The client preserves unrelated fields, tags, relations and collection membership on updates.

Use the Web/Local API creator representation: `{"name":"张三","creatorType":"author"}` for a reviewed single-field name, or `firstName`/`lastName` for a two-field name. The desktop-internal `fieldMode` representation may be accepted on write but returned as `name`, causing an exact-diff conflict on readback.

```powershell
python scripts/library_metadata.py --plan work/metadata-plan.json --report work/metadata-dry-run.json
python scripts/library_metadata.py --plan work/metadata-plan.json --report work/metadata-write.json --apply
```

Use a fresh report path for a new plan. The first command is read-only. The second checks the reviewed state, reuses a saved grant or requests authorization in Zotero, rechecks state, writes one version-guarded batch, and reads the result back. Zotero's `Allow` grants one write and stays in memory only. An explicit `Always Allow` grant is saved in Windows Credential Manager, scoped to this local Zotero database, and reused across processes. Keys never enter plans, reports, console output or the skill package; there is no plaintext fallback. See [authorization.md](authorization.md) for setup, `--auth-mode`, timeout handling, revocation and bounded recovery.

The report records `awaiting_authorization` before the native prompt and distinguishes denial, timeout, missing/expired authorization and uncertain write results. To retry an interrupted attempt, rerun the identical command with `--resume` against its existing report. The exact plan hash must match. Current library data and item versions are rechecked; already verified operations are skipped. Existing schema-1 reports without a plan hash require a fresh report path. A changed plan needs a new report, not `--resume`.

## Readback, interruptions and downstream use

A successful API response is insufficient. New-item automation or other plugins may immediately alter language, creator casing or short titles. Compare actual fields after writing and again before taking the final citation snapshot. Record disagreements and investigate; do not disable plugins or repeatedly rewrite fields to win a race.

The receipt records before/after data, per-operation states and any partial server result. `planned_write_count` is the initial remaining operation count; `write_requests` counts attempted batches, including rejected requests; `write_count` counts operations in a batch whose response was received, not independently verified success. Per-operation readback determines success. If a timeout leaves the result uncertain, read current items first. Running the same reviewed plan without `--apply` reports `already_verified` and zero writes when all expected values are present. If an existing creation key has different values, it blocks rather than creating a duplicate. To correct proven automatic alterations, prepare a new narrow update plan from current versions and concrete before-values; retain the original receipt.

If the observed difference is acceptable after source review (for example an equivalent single-field creator representation), record the submitted and observed values and keep the original receipt. A fresh, explicitly reviewed read-only verification plan may accept those values and return `already_verified`; do not issue a corrective write merely to reproduce an equivalent serialization. Title, author, year and DOI identity conflicts remain substantive and must not be silently normalized away.

After verification, take a fresh collection snapshot for citation matching. A successful library write does not prove the Word document was updated. Continue through native Refresh, save/reopen, mapping/font/link verification and visual QA. Keep uncited library/bibliography entries distinct from unresolved body citations; do not invent a sentence or citation merely to use every imported item.

Official protocol references: [Local API and authorization](https://www.zotero.org/support/dev/web_api/v3/local_api), [version-checked writes](https://www.zotero.org/support/dev/web_api/v3/write_requests).
