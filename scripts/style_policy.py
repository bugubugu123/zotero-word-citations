"""Resolve the bibliography default using actual citations, without editing Word.

Run on native fields or a reviewed static/mixed plan. Unreviewed free-text years
and bracketed mathematics are deliberately not used as citation evidence.
"""
from pathlib import Path
import argparse
import json
import urllib.request
from lxml import etree as E
import citations as C

BASE = 'http://www.zotero.org/styles/china-national-standard-gb-t-7714-2025-'
STYLES = {kind: BASE + kind for kind in ('numeric', 'author-date')}
ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'styles'


def native_form(text, custom=False):
    if custom:
        raise C.Blocked('Custom citation display needs a reviewed citation-system decision')
    if C.NUM.fullmatch(text.strip()):
        return 'numeric'
    if C.YEAR.search(text):
        return 'author-date'  # Only called for positively identified native fields.
    raise C.Blocked('Native citation form is indeterminate; inspect its author/locator semantics')


def resolve(forms, explicit_style=None, citation_system=None):
    if explicit_style:
        return {'style': explicit_style, 'reason': 'explicit style requirement', 'default_applied': False}
    if citation_system:
        forms = [citation_system]
    normalized = {'author-date' if f == 'author-year' else f for f in forms}
    if len(normalized) != 1 or not normalized <= set(STYLES):
        raise C.Blocked('Mixed or indeterminate body citation systems; review before selecting a style')
    kind = normalized.pop()
    path = ASSETS / (STYLES[kind].rsplit('/', 1)[1] + '.csl')
    doc = E.fromstring(path.read_bytes())
    ns = {'c': 'http://purl.org/net/xbiblio/csl'}
    if doc.findtext('c:info/c:id', namespaces=ns) != STYLES[kind]:
        raise C.Blocked('Bundled CSL identity/version mismatch; never substitute the 2015 edition')
    category=doc.find('c:info/c:category',namespaces=ns)
    rights=doc.find('c:info/c:rights',namespaces=ns)
    if ('7714-2025' not in doc.findtext('c:info/c:title',default='',namespaces=ns)
            or category is None or category.get('citation-format')!=kind
            or rights is None or rights.get('license')!='http://creativecommons.org/licenses/by-sa/3.0/'):
        raise C.Blocked('Bundled CSL title, citation system or license mismatch')
    return {'style': STYLES[kind], 'citation_system': kind, 'default_applied': True,
            'reason': 'reviewed system' if citation_system else 'actual body citations',
            'locale': 'zh-CN', 'asset': str(path), 'sha256': C.digest(path)}


def infer(source, plan=None):
    root, _ = C.load_doc(source)
    forms = [native_form(f['text'], f['data'].get('properties', {}).get('custom'))
             for f in C.fields(root) if 'data' in f]
    if plan:
        if plan.get('sha256') != C.digest(source):
            raise C.Blocked('Reviewed plan does not match this saved document')
        for row in plan.get('occurrences', []):
            if row.get('status') == 'excluded':
                continue
            if row.get('status') != 'resolved' or not row.get('keys'):
                raise C.Blocked('Resolve or explicitly review static candidates before style inference')
            forms.append(row['kind'])
    return forms


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', required=True)
    p.add_argument('--plan', help='Reviewed citations.py plan for static or mixed input')
    p.add_argument('--style', help='Only an explicit user/journal/template style requirement')
    p.add_argument('--citation-system', choices=list(STYLES), help='Explicit reviewed body-system decision')
    p.add_argument('--install', action='store_true', help='Install the selected bundled default in running Zotero')
    p.add_argument('--output')
    args = p.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        if args.output and Path(args.output).exists():
            raise C.Blocked('Decision output already exists')
        forms = [] if args.style or args.citation_system else infer(args.source, C.read_json(args.plan) if args.plan else None)
        result = resolve(forms, args.style, args.citation_system)
        if args.install:
            if not result['default_applied']:
                raise C.Blocked('Install explicit nondefault styles through their verified official source')
            request = urllib.request.Request(
                'http://127.0.0.1:23119/connector/installStyle?origin=https%3A%2F%2Fwww.zotero.org%2Fstyles',
                data=Path(result['asset']).read_bytes(), method='POST',
                headers={'Content-Type': 'application/vnd.citationstyles.style+xml', 'X-Zotero-Connector-API-Version': '3'})
            with urllib.request.urlopen(request, timeout=25) as response:
                result['install_http_status'] = response.status
        if args.output:
            C.dump(args.output, result)
        print(json.dumps(result, ensure_ascii=False))
    except (C.Blocked, OSError, ValueError) as exc:
        p.exit(2, 'BLOCKED: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
