# Exceptions and native repair

## Standards, datasets and absent papers

Preserve user-designated manual references. A standard or dataset can be a normal Zotero item, but the skill must not reverse the user's decision to keep it manual without asking. Likewise, library absence and PDF absence are separate audit states.

For static author-year input, the bounded [manual bibliography workflow](manual-bibliography.md) converts resolved groups and explicitly defers others while preserving the reference list. Existing native/static mixtures still use native insertion at selected locations. Keep a stable item-to-entry mapping and rebuild hyperlinks after sorting. The bundled `links.py` maps a plain bibliography by exact title/DOI and creates links only for native citation fields. Deferred manual citation text remains outside its conversion scope.

For numeric text, mixing manually fixed `[n]` with a separately auto-numbered Zotero sequence can produce duplicates or wrong targets. Resolve this concrete choice before changing numbering: either manage all numbered works in Zotero (if authorized), or keep a deliberately manual global sequence and treat the task as a separate native/manual editing workflow. The prototype has no automatic hybrid-numbering engine. Do not import standards or datasets solely to make the script pass.

## Existing citations mixed with static text

Inventory both kinds first. The bounded [mixed numeric route](mixed-numeric.md) can prepare a fully reviewed main-body mixture with a plain bibliography and no active revisions. Other mixtures use native Add/Edit Citation at resolved locations, with source spans identified by context. Preserve existing citationIDs, locators, prefixes, suffixes and suppress-author behavior. Whole-paragraph replacement would remove fields and inline formatting; avoid it.

Do not pass a mixed document into the pure-static batch converter. Do not destroy working fields to turn it into a “clean” static input. A `BLOCKED` batch result is a route change to native repair, not permission to bypass checks.

## Identity disagreements

Author/year strings can be wrong. DOI/title disagreement, two Chen papers, different dissertations and translated Chinese titles need explicit evidence or user clarification. Store the chosen key in the plan/config. Preserve suffixes and citation locators when present; the basic parser is not a locator parser, so use native repair for page-specific or prefix/suffix citations rather than losing them.

## Unsupported structures

Footnotes/endnotes, textboxes, tracked changes, automatic Word bibliography numbering, multiple bibliographies, wrapped citation runs, and citations containing fields other than Zotero need inspection and a native route. Tables may be inventoried, but bibliography replacement requires ordinary body paragraphs. No claim of full coverage should be based on body text scanning alone.

If source scope is introduction-only, do not rebuild the global bibliography using only introduction citations. Existing manuscript metadata, comments, section properties, graphics, equations and noncitation formatting should remain intact.

## Final same-file commit

Default to a manuscript-adjacent editing copy and process directory as specified in [run-files.md](run-files.md). A generic request to repair citations does not imply overwriting the original. An explicit request to keep the same file authorizes the routine final replacement for that manuscript. Work in a candidate until native acceptance, identity/prose verification and link checks pass. Keep recovery evidence in the run directory unless declined, close Word's source handle, compare its saved hash with the plan, replace only that exact file, reopen and inspect. If the source changed meanwhile, stop replacement and rebase the citation plan on the latest saved version.
