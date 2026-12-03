# Default bibliography and citation system

For formatting/insertion jobs without an explicit user, journal or template requirement, use **GB/T 7714—2025**. This is a skill default, not a claim that every journal requires this standard. Explicit requirements already agreed with the user remain in force. Audit-only and Word roundtrip validation do not restyle documents.

Select one coherent CSL style for both citation and bibliography, using actual body citations:

| Body evidence | Default CSL suffix | Bibliography order |
| --- | --- | --- |
| `[1]`, `[1,3]`, `[1–3]`, including superscript bracketed numbers | `china-national-standard-gb-t-7714-2025-numeric` | First citation occurrence |
| `Smith et al. (2024)`, `(Smith, 2024)`, `张三等（2024）` | `china-national-standard-gb-t-7714-2025-author-date` | The CSL author/date sort |

All IDs have the prefix `http://www.zotero.org/styles/`. “First author” here means the author/date citation system, not deleting years or reducing bibliography author lists. Preserve existing narrative author prose, suppress-author, locators and item identity. Do not infer style from Chinese/English language, reference-list numbering or an old Zotero preference. Unsupported name-only, bare superscript, custom, inconsistent or indeterminate forms need a focused review; do not silently choose the majority or substitute the 2015 edition.

## Resolve, install if missing, and pass the decision

For an already-native saved copy:

```powershell
python scripts/style_policy.py --source work/source.docx --output work/style.json
```

For static/mixed input, first review the citation identity plan, then add `--plan work/plan.json`. Only resolved occurrences and actual native citation fields are counted. Equations, ordinary years and bibliography text are not citation evidence. Inspect the inventory for remaining static citations even when native fields exist. Use `--citation-system numeric` or `author-date` only after an explicit/reviewed system decision when automatic inference is insufficient. An explicit journal requirement is passed with `--style <verified-CSL-ID>` and overrides this default.

The two unchanged official CSL assets are bundled in `assets/styles/`. If the chosen default is missing in Zotero, repeat the resolver with `--install` and a fresh output path; it uses Zotero's Connector `installStyle` endpoint. Check the returned ID/hash and installation result. No SQLite writes or metadata write permission are involved. If installation is unavailable, report the precise failure; do not label a fallback as GB/T 7714—2025.

Pass the resolved ID explicitly to `citations.py apply`, `manual_citations.py`, or `word_native.py --style ...`. Use `zh-CN` for the bundled defaults. The low-level native helper intentionally retains current preferences when `--style` is absent; that is **not** the formatting workflow's default selector. Explicitly preserved manual reference lists remain a bounded exception: disclose that they have not been automatically reformatted, rather than claiming the whole bibliography conforms.

## Presentation verification

After native Refresh, check author rendering, punctuation, document-type markers, volume/issue/pages, standards numbers and DOI/URL presentation from the selected CSL. Missing/wrong metadata needs its own evidence-backed repair; do not fabricate it to make the output look complete. Both bundled styles use their official Chinese locale rules, including the CSL-defined author-list truncation term; do not hand-edit the generated text.

Keep Chinese 宋体 and Latin Times New Roman. Rebuild blue citation links after final Refresh. Inspect bibliography paragraph formatting as well as text: inherited first-line indents, conflicting automatic list numbers, inconsistent spacing and tab stops can make a correct CSL result look wrong. For a requested bibliography-format repair, normalize those bibliography paragraphs and their dedicated Word style consistently, without changing body paragraphs or font sizes unnecessarily. Numeric labels should align separately with wrapped reference text; author/date entries should have consistent hanging indentation. Preserve the native field. Verify the final Word save/reopen, full layout and actual link targets.

The CSL source and license are documented in [upstream-comparison.md](upstream-comparison.md). These are community-maintained official-repository implementations; native output validation does not certify every clause of the standard or every possible item type.

For the bundled 2025 styles, `links.py` removes conflicting direct first-line indentation and materializes a private bibliography paragraph style when the native bibliography style inherits from Normal. It retains inherited size/emphasis and CSL hanging indentation/spacing, uses left alignment, and keeps each reference together across page breaks. This prevents Normal's character-unit first-line indent from overriding the bibliography and prevents justification from stretching titles before long DOI/URL lines. Other document styles and body paragraphs are untouched.
