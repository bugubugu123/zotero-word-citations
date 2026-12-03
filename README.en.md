# Zotero Word Citations

English | [中文](README.md)

A skill for Codex and other agents that support `SKILL.md`, connecting Word citations, bibliographies and a local Zotero library. It matches bibliographic identities, helps complete metadata, inserts native fields, and validates the results after Word's Zotero integration refreshes them.

**v0.1.0 · first public version · Windows first.** This is an agent-assisted workflow with reusable Python tools. Complex documents still require reviewed decisions; it is not an unattended converter for arbitrary manuscripts.

## Capabilities

- Match by DOI/title with author/year corroboration; research missing metadata and check the full accessible library before adding records to a selected collection.
- Convert supported numeric or author–date citations into native Zotero fields. Preserve existing citation IDs, canonical item URIs, locators and narrative semantics.
- Execute Zotero Refresh in desktop Word, inspect rendered results, save and reopen the document for validation.
- Default to GB/T 7714—2025 numeric or author–date according to the body citation system; explicit user or journal requirements take priority.
- Add blue internal links to bibliography entries and verify their destinations. Default fonts are SimSun for Chinese and Times New Roman for Latin text.
- Prepare citation contexts and abstract/full-text evidence for agent-reviewed claim checks, including source and evidence limitations.
- Retain all candidates for duplicate labels or identity conflicts. Mark unresolved citations/references in red with yellow highlight and block global renumbering until resolved.

**Correct bibliographic identity does not prove scientific support.** The tools validate identities, evidence provenance, ranges and saved artifacts. Determining whether a source supports a claim requires review of the available source material.

## Requirements and installation

The complete editing workflow needs Windows, desktop Microsoft Word, Zotero Desktop 10+, a working Zotero Word add-in and Python 3.10+. Native acceptance runs used Python 3.12. Keep Zotero running with its local API enabled; writes require local authorization. Word MCP and Computer Use are optional backends. Online research uses the browsing/search capabilities supplied by the agent host.

1. Download the repository and place the complete folder, named `zotero-word-citations`, in your host's configured skills directory. Retain scripts, references and assets; avoid an extra nested repository folder.
2. Install runtime dependencies from that folder:

   ```powershell
   py -3.12 -m pip install -r requirements-windows.txt
   ```

3. For local PDF evidence extraction, also install:

   ```powershell
   py -3.12 -m pip install -r requirements-content-audit.txt
   ```

4. Give the agent the exact saved manuscript path, Zotero collection, required style and overwrite preference. See [authorization.md](references/authorization.md) for write grants and recovery.

Example request:

> Use $zotero-word-citations to organize this Word document. Add its references to my “Manuscript references” Zotero collection, research missing metadata, preserve prose and images, and apply GB/T 7714—2025. Mark and report any uncertain identities before renumbering.

You can instead request a read-only claim/source review. The command-line programs are workflow components; follow the reviewed plans and routing in [commands.md](references/commands.md) rather than invoking conversion without identity review.

## Main tested scenarios

As of 2026-12-03, **all 156 automated tests pass** for the distributed source. These bounded local observations are not cross-platform certification or a measurement of scientific-review accuracy.

| Scenario | Observed result | Boundary |
| --- | --- | --- |
| Numeric singles, groups, ranges, fullwidth brackets, repeats and split runs | Regression coverage and native numeric refresh/order checks | Hidden interior numbers in compressed ranges have no separate clickable glyph |
| Author–date groups, narrative years and Chinese authors | Synthetic Elsevier Harvard document passed native refresh, font/link checks and reopening | GB/T 2025 author–date has rule/asset tests, without equivalent real-manuscript acceptance |
| Long English manuscript with a deliberately manual bibliography | 36-page manuscript: 29 native groups, 21 native works; six groups explicitly deferred; 29 manual references preserved | A bounded partial migration, not complete automatic conversion |
| Chinese mixed citations, foreign-library URIs, wrong bindings and standard editions | One manuscript: 20 groups, 35 cited works and 36 bibliography entries, including one retained uncited standard | Revision acceptance and edition selection had task-specific authorization |
| Subsequent edits to an existing manuscript | Existing IDs preserved; static numbers updated; 15 groups/34 works and native link navigation passed | Reused reviewed mappings; no general automatic incremental scheduler is claimed |
| Known DOIs, records absent from Zotero | 25 new records; 91 native groups across body/captions/tables; 103 item occurrences; 25 bibliography entries | Not a title-only discovery benchmark; no article PDFs downloaded |
| Timed-out writes and local normalization | Readback before recovery; reviewed equivalent field changes accepted; no duplicate creations | No unattended whole-document resume engine |
| Duplicate labels and missing entries | Candidates retained; per-location evidence decisions; unresolved red/yellow marks survived a synthetic native Word roundtrip and visual inspection | Diagnostic safeguards, not automatic semantic classification accuracy |
| GB/T 2025 numeric layout and complex content preservation | Real-manuscript refresh, fonts/indentation/links checked; media, tables and embedded objects independently compared | No clause-by-clause standards certification or universal object-format preservation |
| Legacy `.doc` form with citations inside a table: assisted adaptation | Initial 16 groups/21 works, followed by 29 groups/40 works; 19 new records; native refresh and legacy-format reopening passed | Task-specific adapters and additional identity decisions were used; the general CLI still accepts DOCX |

See [validation.md](references/validation.md) for evidence scope. Private manuscripts, screenshots, abstracts, library snapshots and execution receipts are not published. Individual elapsed times and estimated token counts are not product performance guarantees.

## Operational limits

- By default, an editing copy and a dedicated process directory are created beside the manuscript. Explicit same-file editing is committed only after verification. **Process files are retained, not automatically cleaned up**, and may contain private manuscript/library information. See [run-files.md](references/run-files.md).
- Writes use the official Zotero Local API, never direct SQLite edits. Ordinary Allow grants stay in the current process; only an explicit Always Allow grant is securely cached. Do not publish authorization material or run directories.
- Saved/live state, tracked revisions, mixed fields, notes, textboxes, inherited list labels and managed bibliographies require appropriate routing. Unsupported structures stop the affected batch step; deleting them is not an acceptable workaround.
- General batch conversion does not cover every mixed/table/note combination. Legacy `.doc`, partial-document scope, complex locators and unresolved identities may require native editing or task-specific adaptation.
- Later Refresh/style changes may remove generated links; rebuild and verify them. A refresh with no visible result change is not automatically accepted as proven completion.
- Native Word on macOS/Linux, LibreOffice, complete group-library writes and automatic OCR have not received equivalent acceptance testing. Default collection snapshots include direct bibliographic members, not recursive child collections.

## Development and licensing

```powershell
py -3.12 -m pip install -r requirements-windows.txt -r requirements-content-audit.txt -r tests/requirements.txt
py -3.12 -B -m unittest discover -s tests -v
```

Many API/authorization tests use simulated protocols; they do not replace live Word/Zotero acceptance. Report issues with minimal anonymized samples and sanitized errors, without manuscripts, credentials or full library exports.

Original code/documentation are [MIT licensed](LICENSE). The adapted COM helper retains its upstream MIT notice. Bundled CSL styles remain under CC BY-SA 3.0; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
