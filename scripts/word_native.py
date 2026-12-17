"""Bounded Windows COM refresh/roundtrip on isolated copies, without mouse input.

The worker is a separate process so a modal COM call cannot hang the controller.
No generic VBA execution, no source overwrites, no global WINWORD cleanup.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from lxml import etree as E
import citations as C
from word_com_adapter import REFRESH_MACROS


def style_id(entries):
    custom = entries.get('docProps/custom.xml')
    if not custom:
        raise C.Blocked('Zotero document preferences are missing')
    parts = [(int(p.get('name').rsplit('_', 1)[1]), ''.join(p.itertext()))
             for p in E.fromstring(custom) if p.get('name', '').startswith('ZOTERO_PREF_')]
    data = E.fromstring(''.join(v for _, v in sorted(parts)).encode())
    style = data.find('style')
    if style is None or not style.get('id'):
        raise C.Blocked('Zotero CSL style ID is missing')
    return style.get('id')


def native_snapshot(path, manual_bibliography=False, heading=None, end_heading=None):
    root, entries = C.load_doc(path)
    if root.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo', namespaces=C.NS):
        raise C.Blocked('Tracked changes require native review before automated refresh')
    for name, value in entries.items():
        if name.startswith('word/') and name.endswith('.xml') and name != 'word/document.xml':
            if b'ZOTERO_' in value or b'ADDIN EN.' in value:
                raise C.Blocked('Citation fields outside the main document require review: ' + name)
    fs = C.fields(root)
    if any('ADDIN EN.' in f['code'] for f in fs):
        raise C.Blocked('Mixed EndNote/Zotero fields require migration review')
    rows = []
    for f in fs:
        if 'data' not in f:
            continue
        data = f['data']
        if not data.get('citationID') or not data.get('citationItems'):
            raise C.Blocked('Missing citation ID or empty citation cluster')
        items = []
        for item in data['citationItems']:
            uris = item.get('uris')
            if not uris or not all(isinstance(u, str) and '/items/' in u for u in uris):
                raise C.Blocked('Native citation has no canonical Zotero URI')
            # Database IDs and cached metadata may be updated by Zotero. Keep
            # canonical identity, locators and author-suppression semantics.
            semantic = {k: item[k] for k in ('locator', 'label', 'prefix', 'suffix',
                        'suppress-author', 'author-only') if item.get(k) not in (None, '', False)}
            semantic['uris'] = sorted(uris)
            items.append(json.dumps(semantic, sort_keys=True, ensure_ascii=False))
        rows.append({'id': data['citationID'], 'items': sorted(items), 'text': f['text'],
                     'custom': data.get('properties', {}).get('custom')})
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise C.Blocked('Need nonempty native citations with unique citation IDs')
    bib = [f for f in fs if 'ADDIN ZOTERO_BIBL' in f['code']]
    if not manual_bibliography and len(bib) != 1:
        raise C.Blocked('Need exactly one managed Zotero bibliography')
    if manual_bibliography:
        if bib:raise C.Blocked('Manual mode requires a plain bibliography; do not mix automatic and manual lists')
        ps,start,end=C.boundaries(root,heading,end_heading)
        bibliography='\n'.join(C.text(p) for p in ps[start+1:end] if C.text(p).strip())
    else:
        bibliography=bib[0]['text']
    omitted = {n for f in fs if 'data' in f or 'ADDIN ZOTERO_BIBL' in f['code'] for n in f['nodes']}
    prose = []
    for p in root.iter(C.W+'p'):
        s = ''.join(n.text or '' for n in p.iter(C.W+'t') if n not in omitted and not C.deleted(n))
        if s.strip():
            prose.append(s)
    return {'citations': rows, 'bibliography': bibliography, 'prose': prose,
            'style': style_id(entries), 'manual_bibliography':manual_bibliography}


def verify_native(before, after, expected_style=None, exact_display=False):
    identity = lambda s: [(r['id'], r['items'], r['custom']) for r in s['citations']]
    checks = {
        'citation_ids_items_and_locators_preserved': identity(before) == identity(after),
        'noncitation_prose_and_appendix_preserved': before['prose'] == after['prose'],
        'target_style_present': after['style'] == (expected_style or before['style']),
        'citation_results_nonempty': all(r['text'].strip() for r in after['citations']),
        'bibliography_nonempty': bool(after['bibliography'].strip()),
        'bibliography_not_placeholder': '[ZWC: bibliography requires Zotero Refresh]' not in after['bibliography'],
    }
    if exact_display:
        checks['rendered_results_preserved'] = display(before) == display(after)
    if before.get('manual_bibliography'):
        checks['manual_bibliography_preserved'] = before['bibliography'] == after['bibliography']
    return checks


def display(s):
    return ([r['text'] for r in s['citations']], s['bibliography'])


def navigation_reached(expected, actual, same_document, bibliography_edges=()):
    # Word may normalize a bookmark at the very start of a field result to
    # that field's opening control. Both render at the same bibliography start.
    return same_document and (actual == expected or (expected, actual) in bibliography_edges)


def refresh_ready(before, current, stable_for, quiet_seconds, manual_bibliography=False):
    """A successful Run or file hash change alone is not completion evidence."""
    old = ([r['text'] for r in before['citations']], [r['text'] for r in before['bibliographies']])
    new = ([r['text'] for r in current['citations']], [r['text'] for r in current['bibliographies']])
    populated = bool(current['citations']) and len(current['bibliographies']) == (0 if manual_bibliography else 1) and all(
        r['text'].strip() and '[ZWC: bibliography requires Zotero Refresh]' not in r['text']
        for r in current['citations'] + current['bibliographies'])
    return old != new and populated and stable_for >= quiet_seconds


def transient_read_error(exc):
    # Zotero asynchronously replaces Word fields during Refresh. A read can
    # briefly see a deleted collection member or Word's busy/rejected-call state.
    codes = {getattr(exc, 'hresult', None)}
    info = getattr(exc, 'excepinfo', None)
    if info and len(info) > 5:
        codes.add(info[5])
    return bool(codes & {-2146822347, -2147418111, -2147417846})


def formatting_checks(path, cjk, latin):
    root, _ = C.load_doc(path)
    fs = C.fields(root)
    fonts_ok = blue_ok = True
    for f in fs:
        if 'data' not in f and 'ADDIN ZOTERO_BIBL' not in f['code']:
            continue
        for n in f['nodes']:
            if not (n.text or '').strip():
                continue
            rp = n.getparent().find(C.W+'rPr')
            fonts = rp.find(C.W+'rFonts') if rp is not None else None
            fonts_ok &= fonts is not None and all(fonts.get(C.W+k) == v for k, v in (
                ('eastAsia', cjk), ('ascii', latin), ('hAnsi', latin), ('cs', latin)))
            if 'data' in f:
                color = rp.find(C.W+'color') if rp is not None else None
                blue_ok &= color is not None and color.get(C.W+'val', '').upper() == '0000FF'
    audit = C.inspect_native(path)
    for bookmark in root.iter(C.W+'bookmarkStart'):
        if not bookmark.get(C.W+'name','').startswith('ZWC_'):continue
        paragraph=next((a for a in bookmark.iterancestors() if a.tag==C.W+'p'),None)
        if paragraph is None:fonts_ok=False;continue
        for node in paragraph.iter(C.W+'t'):
            if not (node.text or '').strip():continue
            fonts=node.getparent().find(C.W+'rPr/'+C.W+'rFonts')
            fonts_ok &= fonts is not None and all(fonts.get(C.W+k)==v for k,v in (
                ('eastAsia',cjk),('ascii',latin),('hAnsi',latin),('cs',latin)))
    return {'font_slots_preserved': bool(fonts_ok), 'citations_blue': bool(blue_ok),
            'internal_links_present': audit['internal_link_elements'] + audit['internal_link_fields'] > 0,
            'no_broken_internal_links': not audit['broken_links']}


def link_signature(path):
    """Compare actual citation text-to-target mappings across Word rewrites."""
    root, _ = C.load_doc(path)
    fs = C.fields(root)
    node_targets = {}
    for f in fs:
        m = re.search(r'HYPERLINK\s+.*\\l\s+"?(ZWC_[A-Za-z0-9_]+)', f['code'])
        if m:
            node_targets.update((n, m.group(1)) for n in f['nodes'])
    for h in root.iter(C.W+'hyperlink'):
        anchor = h.get(C.W+'anchor', '')
        if anchor.startswith('ZWC_'):
            node_targets.update((n, anchor) for n in h.iter(C.W+'t'))
    rows = []
    for f in fs:
        if 'data' not in f:
            continue
        spans = []
        for n in f['nodes']:
            anchor, value = node_targets.get(n), n.text or ''
            if not value:
                continue
            if spans and spans[-1][0] == anchor:
                spans[-1][1] += value
            else:
                spans.append([anchor, value])
        rows.append(spans)
    targets = {}
    for b in root.iter(C.W+'bookmarkStart'):
        if b.get(C.W+'name', '').startswith('ZWC_'):
            p = next((a for a in b.iterancestors() if a.tag == C.W+'p'), None)
            targets[b.get(C.W+'name')] = C.text(p) if p is not None else None
    return {'citations': rows, 'targets': targets}


def check_paths(source, output, report):
    source, output, report = (Path(p).resolve() for p in (source, output, report))
    if source.suffix.lower() != '.docx' or not source.is_file():
        raise C.Blocked('Source must be an existing saved DOCX')
    if output.suffix.lower() != '.docx':
        raise C.Blocked('Output must be a DOCX path')
    if len({os.path.normcase(str(p)) for p in (source, output, report)}) != 3:
        raise C.Blocked('Source, output and report must be distinct paths')
    if output.exists() or report.exists():
        raise C.Blocked('Output/report already exists; choose fresh paths')
    if any(source.with_name(name).exists() for name in ('~$' + source.name, '~$' + source.name[2:])):
        raise C.Blocked('Word owner file exists: save and close this source first')
    return source, output, report


def run_worker(request, workspace, timeout, label):
    request_path = workspace / (label + '-request.json')
    receipt_path = workspace / (label + '-worker.json')
    request['receipt'] = str(receipt_path)
    C.dump(request_path, request)
    command = [sys.executable, str(Path(__file__).resolve()), '--worker', str(request_path)]
    with (workspace / (label + '-stdout.log')).open('wb') as stdout, (workspace / (label + '-stderr.log')).open('wb') as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            # Never taskkill all Word instances, or guess ownership after a hang.
            receipt = C.read_json(receipt_path) if receipt_path.exists() else {}
            raise C.Blocked('COM worker timed out; no output published. Inspect isolated Word PID '
                            + str(receipt.get('word_pid', 'unknown')) + ' and ' + str(receipt_path))
    receipt = C.read_json(receipt_path) if receipt_path.exists() else {}
    if process.returncode or receipt.get('status') != 'pass':
        raise C.Blocked(receipt.get('error', 'COM worker failed; inspect logs in ' + str(workspace)))
    return receipt


def worker(request):
    if request.get('com_deps'):
        import site
        site.addsitedir(request['com_deps'])
    import pythoncom
    import win32com.client
    import win32process
    from word_com_adapter import invoke_refresh, zotero_snapshot
    receipt = {'status': 'running', 'mode': request['mode']}
    receipt_path = request['receipt']
    pythoncom.CoInitialize()
    word = document = bootstrap = None
    owned = False
    try:
        existing_pids = set(win32process.EnumProcesses())
        word = win32com.client.DispatchEx('Word.Application')
        bootstrap = word.Documents.Add()
        _, word_pid = win32process.GetWindowThreadProcessId(int(bootstrap.ActiveWindow.Hwnd))
        if not word_pid or word_pid in existing_pids:
            raise C.Blocked('COM did not create an isolated Word process; refusing to reuse live Word')
        owned = True
        receipt['word_pid'] = word_pid
        C.dump(receipt_path, receipt)
        bootstrap.Close(SaveChanges=0)
        bootstrap = None
        word.Visible = False
        word.DisplayAlerts = 0
        templates = [str(word.Templates(i).FullName) for i in range(1, int(word.Templates.Count)+1)]
        receipt['zotero_template_loaded'] = any(Path(p).name.casefold() == 'zotero.dotm' for p in templates)
        if request['mode'] == 'refresh' and not receipt['zotero_template_loaded']:
            raise C.Blocked('Zotero.dotm is not loaded in the isolated Word instance')
        path = str(Path(request['document']).resolve())
        document = word.Documents.Open(path, ConfirmConversions=False, ReadOnly=False, AddToRecentFiles=False)
        if os.path.normcase(str(document.FullName)) != os.path.normcase(path) or document.ReadOnly:
            raise C.Blocked('Word did not open the exact writable working copy')
        if document.TrackRevisions or document.Revisions.Count:
            raise C.Blocked('Word reports active tracking or revisions')
        document.Activate()
        before = zotero_snapshot(document)
        receipt['before'] = before
        C.dump(receipt_path, receipt)
        if request['mode'] == 'refresh':
            receipt['macro'] = invoke_refresh(word, request['macro'])
            C.dump(receipt_path, receipt)
            deadline = time.monotonic() + request['refresh_timeout']
            last = None
            changed_at = time.monotonic()
            while True:
                pythoncom.PumpWaitingMessages()
                try:
                    current = zotero_snapshot(document)
                except pythoncom.com_error as exc:
                    if not transient_read_error(exc):
                        raise
                    receipt['transient_read_retries'] = receipt.get('transient_read_retries', 0) + 1
                    last, changed_at = None, time.monotonic()
                    if changed_at >= deadline:
                        raise C.Blocked('Word remained busy while reading refresh results') from exc
                    time.sleep(0.5)
                    continue
                fingerprint = json.dumps(current, ensure_ascii=False, sort_keys=True)
                if fingerprint != last:
                    changed_at, last = time.monotonic(), fingerprint
                if refresh_ready(before, current, time.monotonic()-changed_at, request['quiet_seconds'], request.get('manual_bibliography',False)):
                    receipt['observable_render_update'] = True
                    receipt['stable_seconds'] = time.monotonic()-changed_at
                    break
                if time.monotonic() >= deadline:
                    raise C.Blocked('Refresh completion unproven: no changed, populated, stable citation results. '
                                    'An already-current document may be a no-op; inspect natively instead of claiming success.')
                time.sleep(0.5)
        current = zotero_snapshot(document)
        document.Save()
        receipt['saved'] = bool(document.Saved)
        if not receipt['saved']:
            raise C.Blocked('Word did not report a successful save')
        document.Close(SaveChanges=0)
        document = None
        document = word.Documents.Open(path, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False)
        after = zotero_snapshot(document)
        receipt['reopened_readonly'] = bool(document.ReadOnly)
        receipt['reopen_snapshot_equal'] = current == after
        receipt['after'] = after
        if not receipt['reopened_readonly'] or not receipt['reopen_snapshot_equal']:
            raise C.Blocked('Native reopen changed Zotero fields or displayed results')
        if request.get('pdf'):
            document.ExportAsFixedFormat(str(Path(request['pdf']).resolve()), 17)
        if request.get('follow_links'):
            document.Activate()
            owned_links=[i for i in range(1,int(document.Hyperlinks.Count)+1)
                         if str(document.Hyperlinks(i).SubAddress).startswith('ZWC_')
                         and not document.Hyperlinks(i).Address]
            if not owned_links:raise C.Blocked('No internal links available for native follow test')
            followed=[]
            for i in sorted({owned_links[0],owned_links[len(owned_links)//2],owned_links[-1]}):
                hyperlink=document.Hyperlinks(i);anchor=str(hyperlink.SubAddress)
                expected=int(document.Bookmarks(anchor).Range.Start)
                hyperlink.Follow(NewWindow=False,AddHistory=False)
                actual=int(word.Selection.Range.Start)
                edges=[(int(f.Result.Start),int(f.Code.Start)-1) for f in document.Fields
                       if 'ADDIN ZOTERO_BIBL' in str(f.Code.Text)]
                same_document=Path(str(word.Selection.Document.FullName)).resolve()==Path(path).resolve()
                if not navigation_reached(expected,actual,same_document,edges):
                    raise C.Blocked(f'Native hyperlink navigation did not reach its bibliography bookmark: {actual} != {expected}')
                followed.append({'anchor':anchor,'expected_position':expected,'actual_position':actual})
            receipt['native_follow_checks']=followed
        receipt['status'] = 'pass'
    except Exception as exc:
        receipt['status'], receipt['error'] = 'blocked', str(exc)
    finally:
        # Write diagnostic state before cleanup, which itself can be blocked by a modal.
        C.dump(receipt_path, receipt)
        try:
            if document is not None:
                document.Close(SaveChanges=0)
            if bootstrap is not None:
                bootstrap.Close(SaveChanges=0)
            if owned:
                word.Quit(SaveChanges=0)
        except Exception as exc:
            receipt['status'], receipt['error'] = 'blocked', 'Word cleanup failed: ' + str(exc)
        finally:
            pythoncom.CoUninitialize()
        C.dump(receipt_path, receipt)
    return 0 if receipt['status'] == 'pass' else 2


def execute(args):
    source, output, report_path = check_paths(args.source, args.output, args.report)
    source_hash = C.digest(source)
    plan = C.read_json(args.plan) if args.plan else None
    config = plan.get('config', {}) if plan else {}
    heading = args.heading or config.get('heading')
    end_heading = args.end_heading or config.get('end_heading')
    snapshot_args={'manual_bibliography':args.manual_bibliography,'heading':heading,'end_heading':end_heading}
    before = native_snapshot(source,**snapshot_args)
    if args.links:
        root, _ = C.load_doc(source)
        C.boundaries(root, heading, end_heading)
    if args.pdf and not args.links:
        raise C.Blocked('--pdf requires --links to export the final linked result')
    if args.follow_links and not args.links:
        raise C.Blocked('--follow-links requires --links')
    if args.sync_year_suffixes and not args.manual_bibliography:
        raise C.Blocked('--sync-year-suffixes is only for a preserved manual bibliography')
    output.parent.mkdir(parents=True, exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix='.zwc-run-', dir=output.parent))
    report = {'status': 'blocked', 'source': str(source), 'source_sha256': source_hash,
              'output': str(output), 'workspace': str(workspace), 'mode': args.mode}
    try:
        if sys.platform != 'win32':
            raise C.Blocked('Native automation requires Windows and Word Desktop')
        if args.mode == 'refresh':
            try:
                with urllib.request.urlopen('http://127.0.0.1:23119/connector/ping', timeout=3) as response:
                    if response.status != 200:
                        raise OSError('Zotero is not ready')
            except OSError as exc:
                raise C.Blocked('Start Zotero Desktop before refreshing') from exc
        elif args.style:
            raise C.Blocked('A style change requires refresh mode')
        candidate = workspace / 'candidate.docx'
        if args.style:
            root, entries = C.load_doc(source)
            C.set_style(entries, args.style, args.locale)
            C.save_doc(candidate, root, entries, source)
        else:
            shutil.copy2(source, candidate)
        request = {'document': str(candidate), 'mode': args.mode, 'macro': args.macro,
                   'manual_bibliography':args.manual_bibliography,
                   'com_deps': str(Path(args.com_deps).resolve()) if args.com_deps else None,
                   'refresh_timeout': args.timeout - 20, 'quiet_seconds': args.quiet_seconds}
        report['native'] = run_worker(request, workspace, args.timeout, 'native')
        after = native_snapshot(candidate,**snapshot_args)
        if args.manual_bibliography and any(C.NUM.search(r['text']) for r in after['citations']):
            raise C.Blocked('Numeric results cannot be combined with this manually maintained author-year bibliography')
        report['checks'] = verify_native(before, after, args.style, args.mode == 'roundtrip')
        if not all(report['checks'].values()):
            raise C.Blocked('Native identity/prose/style checks failed')
        if plan:
            report['plan_verification'] = C.verify_plan(plan, candidate)
            if not report['plan_verification']['passed']:
                raise C.Blocked('Source-plan verification failed')
        if args.sync_year_suffixes:
            import manual_citations
            synced=workspace/'suffix-synced.docx'
            report['manual_reference_updates']=manual_citations.sync_year_suffixes(candidate,synced,heading,end_heading)
            candidate=synced
        if args.links:
            import links
            linked = workspace / 'linked.docx'
            report['links'] = links.link(candidate, linked, heading=heading, end_heading=end_heading,
                                        cjk_font=args.cjk_font, latin_font=args.latin_font)
            linked_before = native_snapshot(linked,**snapshot_args)
            links_before = link_signature(linked)
            request.update(document=str(linked), mode='roundtrip')
            request['follow_links']=args.follow_links
            if args.pdf:
                request['pdf'] = str(workspace / 'preview.pdf')
            report['linked_roundtrip'] = run_worker(request, workspace, args.timeout, 'linked')
            linked_after = native_snapshot(linked,**snapshot_args)
            report['linked_checks'] = verify_native(linked_before, linked_after, exact_display=True)
            report['linked_checks'].update(formatting_checks(linked, args.cjk_font, args.latin_font))
            report['linked_checks']['link_text_and_targets_preserved'] = links_before == link_signature(linked)
            if not all(report['linked_checks'].values()):
                raise C.Blocked('Linked Word roundtrip changed fields, prose, fonts or links')
            candidate = linked
        report['audit'] = C.inspect_native(candidate)
        if C.digest(source) != source_hash:
            raise C.Blocked('Source changed during the operation; nothing published')
        # Exclusive creation: never overwrite a file created by another process.
        with output.open('xb') as dest, candidate.open('rb') as src:
            shutil.copyfileobj(src, dest)
        report.update(status='pass', output_sha256=C.digest(output), source_unchanged=True)
        if args.pdf:
            report['preview_pdf'] = str(workspace / 'preview.pdf')
    except Exception as exc:
        report['error'] = str(exc)
    try:
        report['source_unchanged'] = C.digest(source) == source_hash
    except OSError:
        report['source_unchanged'] = False
    C.dump(report_path, report)
    print(json.dumps({k: report[k] for k in ('status', 'output', 'workspace', 'error') if k in report}, ensure_ascii=False))
    return 0 if report['status'] == 'pass' else 2


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) == 3 and sys.argv[1] == '--worker':
        from check_update import require_supported
        require_supported()
        request = C.read_json(sys.argv[2])
        try:
            return worker(request)
        except Exception as exc:
            C.dump(request['receipt'], {'status': 'blocked', 'error': str(exc)})
            return 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--mode', choices=['refresh', 'roundtrip'], default='refresh')
    parser.add_argument('--style')
    parser.add_argument('--locale', default='en-US')
    parser.add_argument('--plan')
    parser.add_argument('--links', action='store_true')
    parser.add_argument('--manual-bibliography',action='store_true',help='Explicit author-year mode retaining a plain bibliography')
    parser.add_argument('--follow-links',action='store_true',help='Follow representative owned internal links in the native Word copy')
    parser.add_argument('--sync-year-suffixes',action='store_true',help='Synchronize only disambiguation suffixes in a preserved manual bibliography')
    parser.add_argument('--heading')
    parser.add_argument('--end-heading')
    parser.add_argument('--cjk-font', default='宋体')
    parser.add_argument('--latin-font', default='Times New Roman')
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--quiet-seconds', type=float, default=4)
    parser.add_argument('--macro', choices=REFRESH_MACROS, default='ZoteroRefresh')
    parser.add_argument('--com-deps', help='Optional directory containing a local pywin32 installation')
    parser.add_argument('--pdf', action='store_true', help='Export a final preview PDF into the run directory')
    args = parser.parse_args()
    from check_update import require_supported
    require_supported()
    if args.timeout < 30 or args.quiet_seconds < 2 or args.quiet_seconds >= args.timeout - 20:
        parser.error('Use timeout >= 30 seconds and 2 <= quiet-seconds < timeout - 20')
    try:
        return execute(args)
    except (C.Blocked, OSError, ValueError) as exc:
        parser.exit(2, 'BLOCKED: ' + str(exc) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
