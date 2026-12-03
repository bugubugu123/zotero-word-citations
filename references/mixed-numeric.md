# Mixed native and static numeric citations

`scripts/mixed_numeric.py` is a bounded migration helper, not an automatic repair guesser. It handles native Zotero groups plus bracketed static numeric citations in direct main-body paragraphs, with a plain source bibliography. All citations and references must be resolved. It preserves native citationIDs, item order, locators, prefixes, suffixes and author suppression; replaces only reviewed item identities; and checks noncitation prose and appendices.

The helper refuses active revisions, existing managed bibliography fields, EndNote fields, out-of-body Zotero citations, custom citations, incomplete maps, complex spans and unreviewed cross-reference overlaps. Ordinary author footnotes without citations can remain. Accept revisions only under the user's copy-specific authorization. This route does not implement mixed unresolved manual/automatic numbering.

## Review plan

Capture the original bibliography's actual displayed numbering, including Word list numbering when the numeral is not XML text. Never infer its identity from Zotero collection order. Inspect every bracketed number against context, since mathematical brackets are not citations.

A schema-1 JSON plan contains:

- `reviewed: true`, `source`, `sha256`, `library_sha256` (from `mixed_numeric.library_hash`), `style`, `locale`, and optional `heading` / `end_heading`.
- `native`: every existing group in document order, each with `citation_id`, exact original JSON `before`, ordered target `keys`, and an evidence-based `reason`.
- `static`: every supported static group with zero-based XML `paragraph`, character `start` / `end`, exact `text`, and ordered target `keys` resolved through the bibliography.
- `references`: every original entry with zero-based `paragraph`, actual original `number`, exact `text`, and resolved `key`.
- `reference_fields`: only explicitly reviewed numeric Word REF citations with exact `paragraph`, `code` and `text`. Other REF/PAGEREF fields stay protected.
- `uncited_keys`: explicit retention of entries not cited in the body. These go into Zotero bibliography `uncited`; no body citation is invented.

The synthetic fixture in `tests/test_mixed_numeric.py` demonstrates the complete schema. Keep real manuscript/library data outside the installable skill.

```powershell
python scripts/mixed_numeric.py --plan work/mixed-plan.json --library work/library.json --output work/candidate.docx --report work/candidate-receipt.json
python scripts/word_native.py --source work/candidate.docx --output work/final.docx --report work/native-report.json --links --follow-links --pdf
```

Do not pass the mixed plan to `word_native.py --plan`; that option uses the older static-source schema. The mixed helper validates conversion; the native adapter preserves the resulting native IDs/URIs/prose through Refresh and roundtrips.

The candidate bibliography contains a visible pending-refresh sentinel. An empty ADDIN bibliography was skipped by Zotero's Word field enumeration in the real mixed-document test. Native Refresh must replace the sentinel; a remaining sentinel cannot count as completion. Refresh may legitimately renumber references according to first occurrence.

If post-refresh linking fails, retain the successfully refreshed intermediate and repair the specific mapping issue. Use `--mode roundtrip --links` for subsequent formatting validation when no bibliographic changes require Refresh. Preserve the successful Refresh receipt; roundtrip alone never proves Refresh.
