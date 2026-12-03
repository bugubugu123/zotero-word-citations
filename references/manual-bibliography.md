# Partial author-year migration with a manual bibliography

Use this route when the user wants the existing reference list preserved and only confidently matched body citations converted. Typical reasons are absent standards, missing library items or incomplete metadata. Do not quietly turn an automatic-bibliography task into this mode.

## Preconditions and decisions

- The saved input has static author-year body citations, no existing native citation fields, and no active tracked changes. If revision acceptance is authorized, accept only in the agreed working copy through Word, record revision counts and retain the original hash.
- Every detected citation group is either resolved or explicitly listed in `exclude_citations`. A mixed group containing an unresolved item stays entirely manual; report it even if another member is native elsewhere.
- Match against the selected collection snapshot by DOI/title and author/year evidence. Missing PDFs do not make an otherwise valid bibliographic record unusable. A translated title alone is not an identity mismatch; incomplete or unapproved English author representation can still require deferral in an English manuscript.
- Preserve all reference paragraphs, including uncited items. A pre-existing isolated bibliography field can be frozen to its displayed text only under the explicit `freeze_existing_bibliography` decision. Never unlink working citation fields as a shortcut.

## Reviewed configuration

```json
{
  "input_mode": "author-year",
  "preserve_manual_bibliography": true,
  "freeze_existing_bibliography": true,
  "citation_aliases": {"(Smith et al. 2023)": ["ABCD1234"]},
  "exclude_citations": ["(Unknown et al. 2010)"]
}
```

`freeze_existing_bibliography` is unnecessary when no bibliography field exists. Use real confirmed keys. Aliases apply to every occurrence of the exact text: inspect all locations before using a repeated or year-only alias. Year-only aliases still need recognized preceding narrative author text and retain `suppress-author`. Different works with identical citation strings require position-aware native repair; do not choose one global alias arbitrarily.

```powershell
python scripts/citations.py plan --source accepted-copy.docx --library work/library.json --config config.json --output work/plan.json
python scripts/manual_citations.py --plan work/plan.json --library work/library.json --output work/candidate.docx --style http://www.zotero.org/styles/american-society-of-civil-engineers
python scripts/word_native.py --source work/candidate.docx --output work/final.docx --report work/native.json --plan work/plan.json --manual-bibliography --sync-year-suffixes --links --follow-links --pdf
```

Add `--com-deps` if required by the Windows runtime. The selected CSL must be an author-year style. The adapter rejects numeric results with this manual reference list; this is not a safe way to switch to `[1]`.

## Formatting and acceptance

Native Refresh must produce observed changed, populated, stable citation results. This mode requires zero managed bibliography fields; the normal automatic route still requires one. Before suffix synchronization, the adapter requires the manual reference text to remain exact. It verifies citationIDs, canonical URIs, locators, author suppression, prose and saved/reopened results.

`--sync-year-suffixes` makes only narrowly scoped changes such as `2023` to `2023b` in an exactly mapped reference paragraph, after Zotero has assigned the displayed suffix. It never changes the four-digit publication year or reorders the list. The current helper derives suffixes from single-work fields; a work appearing only in groups requires separate review. This step is not a complete manual bibliography formatter.

After Refresh, links map each native work to exactly one reference paragraph by DOI/exact title. Native citation results become blue. Citation results and linked reference paragraphs use 宋体 in the eastAsia font slot and Times New Roman in ascii/hAnsi/cs; unrelated/manual-only text keeps its original formatting. Grouped author-year fields link the individual years; narrative author prose outside a year field stays unchanged. `--follow-links` tests representative internal links in Word and verifies the reached bookmark position.

Inspect the final pages, compare original media/equations/tables, and report pre-existing draft layout problems separately from citation regressions. A source can contain blue static text: color alone never proves a native citation.

Deliver counts of fields, item occurrences, unique works, deferred groups and retained references. List collection items absent from native fields separately from items absent from any body mention. Explain that future Zotero Refresh updates body citations, while this deliberately manual reference list needs a separate update. Rebuild and verify links after future citation/style changes.
