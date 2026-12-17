# Validation record — public summary

The v0.1.0 baseline passed 156 tests on 2026-12-03. v0.1.1 passes 204 tests locally on Windows/Python 3.12 on 2026-12-04. Counts below summarize finite runs, not independent expert accuracy measurements, performance guarantees or universal Word compatibility certification. Private source manuscripts, library records and execution receipts are deliberately not distributed.

## v0.1.2 verification

On 2026-12-17 the local Windows / Python 3.12 suite passed 250 tests, including 22 update-policy tests and 24 installer tests. The simulations used synthetic releases, temporary VERSION files and isolated caches. They cover optional patch details and acknowledgments, numeric series boundaries, skipped releases, muted reminders, failed or skipped network checks, stale or corrupt preference caches, reloading a compatible version, and CLI exit status. Fourteen subprocess cases cover task commands and the Word worker before document access. The historical v0.1.0 and v0.1.1 ZIPs do not acquire these rules remotely.

The installer tests simulate a full folder replacement, next-process startup, optional and required upgrades, failure during activation, rollback, interrupted updates between both folder moves and after activation, and offline recovery. They exercise exclusive access, corrupt preferences, asset and checksum mismatches, unsafe ZIP paths, file changes during download and broken business entry points. The startup check runs all 14 CLI help commands, both before activation and at the installed path. The tests verify that old-only files stay in the backup. A separate read-only download verified the published v0.1.1 release asset digests and demonstrated that the updater declines a downgrade.

These are local tests. A successful release check does not prove that a new installation has loaded in a running host session. The tests do not measure citation accuracy or exercise live Word changes, Zotero library writes, actual grants, remote CI or unattended installation.

## v0.1.1 verification

- **Unit and simulated-protocol tests:** 204 passed; 48 added since v0.1.0 (19 authorization/setup tests and 29 release-check tests). Authorization coverage adds zero-write preauthorization, cache-only diagnostics, explicit renewal, setup receipts, communication-versus-denial errors, failed secure storage, Ctrl+C and uncertain-write readback. Update coverage includes numeric versions, invalid/missing versions, stable-only responses, 24-hour success/failure caching, manual refresh, corrupted/unwritable storage, concurrency, preferences, notice acknowledgment, public request fields and nonfatal failure.
- **Windows integration:** the existing synthetic credential test passes across processes and cleans up its isolated test namespace. It does not use real grants or alter the user's stored authorization.
- **Live read-only checks:** the official GitHub Releases API was reachable. The actual Zotero local endpoint was unavailable; `local_auth.py status --report` returned `local_api_unavailable`, zero writes and a saved recovery hint. No grant prompt or real library write was attempted.
- **Distribution:** the existing workflow's actual Python packager was executed against a reviewed tracked-file manifest. ZIP structure, SHA256, full extraction and file hashes, required scripts/styles/docs/licenses, README image links, isolated full-folder replacement, obsolete-file absence, version detection and rollback were checked. No private manuscripts, library data, real credentials or task receipts are in the manifest.
- **Documentation and graphics:** Chinese/English authorization and update rules align with the script options. The overview was inspected and retained; the bilingual authorization diagram was regenerated and visually inspected, removing the planned Computer Use grant branch. All five badge URLs returned SVG successfully. Release, download and test badges reflect their providers' cache; download totals include all release attachments, not users.
- **CI compatibility:** [checkout v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1) and [setup-python v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0) use Node 24, requiring runner 2.327.1+; this workflow uses GitHub-hosted runners. Publication still requires successful tests, reads VERSION, serializes release jobs, leaves existing releases unchanged and produces a ZIP plus SHA256SUMS. See the repository's [Actions runs](https://github.com/bugubugu123/zotero-word-citations/actions/workflows/tests.yml) for actual remote outcomes; local tests alone do not prove remote CI success.

**Not rerun in this release:** real Zotero grants, real Word citation insertion/refresh, native layout/link acceptance and non-Windows Word workflows. Historical manuscript scenarios below remain historical evidence; this release does not add a claim of universal native acceptance. The version checker never installs code; status-only authorization cannot validate a server grant. Abrupt process termination preserves the last atomic receipt but does not guarantee a final interruption event.

## Native Word and Zotero scenarios

| Scenario | Observed acceptance | Coverage boundary |
| --- | --- | --- |
| Numeric IEEE / zh-CN synthetic document | 4 citation fields, 7 item occurrences, 3 works; refreshed numbering, bibliography, fonts, links, saved reopening | Includes old [3] becoming [1], repeats, groups and ranges |
| Author–date Elsevier Harvard / en-US synthetic document | 3 fields, 4 occurrences, 3 works; grouped/narrative years, split runs and Chinese literal author | Not a native GB/T 2025 author–date manuscript test |
| Existing linked numeric document switched to author–date | IDs, URIs, locator semantics, prose and appendix preserved through refresh and relinking | No-change refresh correctly remains unproven rather than being accepted from elapsed time/hash alone |
| English manuscript with explicitly manual bibliography | 36 pages; 29 native groups, 31 item occurrences, 21 distinct native works; six deferred groups; all 29 manual entries retained | Partial, disclosed migration; accepting revisions had task-specific authorization |
| Chinese mixed numeric manuscript | 11 native groups plus nine static/REF locations became 20 native groups; 42 occurrences, 35 cited works and 36 references, including one retained uncited standard | Foreign URIs, a wrong item binding, short Chinese title matching and bibliography sentinel handled in a reviewed bounded route |
| Follow-up mixed-manuscript repair | 14 groups/33 cited works/34 references, then 15 groups/34 cited works/34 references in a later edit | Existing IDs retained; standard edition selected by user; unrelated record removal was separately authorized outside the narrow metadata CLI |
| GB/T 7714—2025 numeric layout | 15 groups, 36 occurrences, 34 works/references; 25 visible links, 34 targets, no broken targets; 11 pages inspected | Noncitation prose/tables and 34 image parts preserved; OLE-to-VSDX changes independently checked for identical payloads |
| DOI-assisted new-library import | All 25 references absent from accessible library; 25 created; 91 native citation groups, 103 occurrences, 25 works/references; 102 visible-number links, 25 targets | DOI-known import, not a title-only discovery benchmark; two tables/eight image parts preserved; 11 pages inspected |
| Legacy DOC application form, initial repair | 23 source entries deduplicated into 21 works; 16 native groups; 16 new records/five reused; 14 pages; native refresh, link navigation and DOC reopening passed | Form bibliography is inside a table; task-specific conversion/cache repair was used, not a new universal CLI mode |
| Legacy DOC form, later expansion | 12 existing groups preserved plus 17 new groups = 29 groups, 40 works; 19 new records; missing identities supplied by user and publisher-checked | Managed bibliography and static table citations required task-specific preparation; final 15-page DOC checked; paragraph spacing adjusted for a split reference |

Real manuscript runs checked identities, prose, native saved results, visible fonts and link destinations. Representative links were actually followed in Word. Link-element counts vary with run splitting and are not equivalent to citation counts. Compressed ranges can hide interior numbers and therefore cannot offer a separate link for every work.

## Content review and conflict diagnostics

A synthetic set of six citation locations exercised an intentional wrong-source association and a 50% versus 5% numerical conflict. A real evidence-assisted review recorded 35 locations: two supported selected claims, 13 partially supported, one suspected mismatch, two source-internal conflicts and 17 insufficient-evidence cases. Complete records do not mean complete scientific verification. Reusing unchanged contexts/evidence reused the reviews; changed source dependencies invalidate them.

A separate mixed-manuscript content review covered 20 locations: three supported selected claims, 11 partial/scope-limited, one suspected mismatch with a candidate and five insufficient. Specific geometry definitions, formulas, figures and standard clauses require appropriate original evidence. Metadata-only matching does not establish support. One initial interpretation was withdrawn after checking a contradictory conclusion in the source; source-internal inconsistency is reported separately.

Duplicate-label tests retain every candidate and independent occurrence context, reject global number overrides, and prevent conversion while identity conflicts remain. Preliminary decisions require quoted, identity-verified evidence, coverage of competing candidates and a unique supported choice. Keyword matches alone cannot clear a conflict. Web retrieval and semantic interpretation remain agent work.

A synthetic document with two ambiguous body [1] citations, two bibliography [1] entries and one normal [2] was marked red/yellow at the four problem ranges. Native Word save/reopen, PDF export and visual inspection preserved those marks and normal text. No Zotero Refresh or library write occurred in that diagnostic test. This demonstrates formatting/protection, not automatic resolution accuracy.

## Metadata authorization and recovery

Controlled API tests cover remembered grants, ordinary one-shot Allow, cached-only mode, denial, timeout, rate limiting, expired grants, at most one renewal after a cached-key 401, database isolation, unavailable secure storage, source changes during authorization and exact-plan recovery. A real Windows vault test uses only a synthetic credential in a unique test namespace and removes it afterward; it does not grant Zotero access.

In the 25-record manuscript run, the write response timed out after records persisted. Readback prevented duplicate creation. Equivalent creator serialization, language/date normalization and reviewed casing differences were accepted in an explicit read-only plan. The later 19-record form expansion similarly read back local normalizations without blindly overwriting them. This is metadata-batch recovery, not unattended whole-document resume.

## Automated test scope and reproducibility

The 156-test suite covers numeric and author–date parsing, fullwidth/range/split-run cases, identity conflicts, duplicate DOI/title conflicts, standard editions, source/library hash drift, prose/appendix preservation, managed/manual/mixed routes, evidence provenance and quotations, incremental review invalidation, native refresh completion checks, macro allowlisting, no-op blocking, hyperlinks, font slots, layout isolation, authorization/recovery, adjacent run paths, cross-day sequences and red/yellow diagnostic ranges.

Run the commands in either README. Tests are deterministic checks, many using synthetic documents or mocked protocols; they do not execute every live acceptance scenario. A generic numeric pass is not proof of compliance with a particular journal or every clause of GB/T. GB/T 2025 author–date has selection/asset checks but lacks equivalent real-manuscript native acceptance.

## Unvalidated/generalization limits

No blanket acceptance is claimed for native Word on macOS/Linux, LibreOffice, group-library writes, all footnote/endnote/textbox stories, arbitrary locators, all mixed/table/managed-bibliography combinations, automatic OCR, general list-number parsing or introduction-only migration. Legacy DOC successes above used one-off adapters. No general automatic preflight/search/import engine or automatic scientific citation replacement is implemented. Novice usability, broad precision/recall and quantified time/cost savings have not been established.

Refresh can remove generated bookmarks/links; rebuild and verify them after later edits. A retained failed candidate is not a deliverable. See the entrypoint and mode-specific references for the supported routes.

## Upstream reproduction evidence

Pinned comparisons are in [upstream-comparison.md](upstream-comparison.md). One upstream nine-test suite passed; additional fixtures exposed a split-run detection limit. Another reproduction converted simple/grouped numbers but missed ranges/fullwidth forms and lost an appendix in a disposable fixture. These are scoped observations at pinned commits, not claims about current upstream releases. Only the explicitly attributed MIT COM helpers and licensed CSL assets are distributed here.
