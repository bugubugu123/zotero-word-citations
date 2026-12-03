"""Small COM helpers adapted from MIT-licensed zotero-word-citations-skill.

Source: mingruiy270-debug/zotero-word-citations-skill, eab99689b6b2.
Copyright (c) 2026 zotero-word-citations-skill contributors.
The complete upstream license is in references/licenses/mingruiy-MIT.txt.
"""

REFRESH_MACROS = (
    "ZoteroRefresh",
    "Zotero.ZoteroRefresh",
    "Zotero.dotm!Zotero.ZoteroRefresh",
)


def invoke_refresh(word, macro="ZoteroRefresh"):
    # Unlike upstream, do not retry after an ambiguous COM failure: the first
    # request might already have reached Zotero. A retry is a separate attempt.
    if macro not in REFRESH_MACROS:
        raise ValueError("Only the installed Zotero Refresh command is supported")
    word.Run(macro)
    return macro


def read_preferences(document):
    parts = []
    properties = document.CustomDocumentProperties
    for index in range(1, int(properties.Count) + 1):
        prop = properties(index)
        name = str(prop.Name)
        if name.startswith("ZOTERO_PREF_"):
            parts.append((int(name.rsplit("_", 1)[1]), str(prop.Value)))
    return "".join(value for _, value in sorted(parts))


def zotero_snapshot(document):
    """Main-story fields only; the controller rejects citations in other stories."""
    citations, bibliographies = [], []
    for index in range(1, int(document.Fields.Count) + 1):
        field = document.Fields(index)
        code = str(field.Code.Text).strip()
        result = str(field.Result.Text)
        if "ADDIN ZOTERO_ITEM CSL_CITATION" in code:
            citations.append({"code": code, "text": result})
        elif "ADDIN ZOTERO_BIBL" in code:
            bibliographies.append({"code": code, "text": result})
    return {"citations": citations, "bibliographies": bibliographies,
            "preferences": read_preferences(document)}
