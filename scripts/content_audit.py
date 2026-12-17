"""Read-only citation-content review packets, evidence validation and reuse.

Semantic judgments are made by the reviewing agent, never by retrieval scores.
No Word or Zotero mutations, network calls, external model or sibling skill.
"""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path
import citations as C

VERSION = 1
STATUSES = {'supported', 'partial', 'contradicted', 'suspected_mismatch', 'insufficient', 'source_conflict'}
LABELS = {'supported':'找到支持证据', 'partial':'部分支持', 'contradicted':'存在冲突证据',
          'suspected_mismatch':'疑似错引', 'source_conflict':'来源内部不一致', 'insufficient':'资料不足', 'pending':'待核查'}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def clean(value):
    # Strip known markup, not scientific comparisons such as x < 5 and y > 3.
    markup = r'</?(?:jats:)?(?:p|div|span|br|i|b|em|strong|sup|sub|title|sec|italic|bold)(?:\s[^>]*)?/?>'
    return re.sub(r'\s+', ' ', html.unescape(re.sub(markup, ' ', value or '', flags=re.I))).strip()


def canonical(uri):
    return re.sub(r'^https?://(?:www\.)?zotero.org/', 'http://zotero.org/', uri or '').rstrip('/')


def fresh_write(path, value):
    if Path(path).exists():
        raise C.Blocked('Output exists; use a fresh report path')
    C.dump(path, value)


def prepare(source, library, config=None):
    config = config or {}
    inventory = C.inventory(source, library, config)
    root, entries = C.load_doc(source)
    ps, start, end = C.boundaries(root, config.get('heading'), config.get('end_heading'))
    records = {}
    keys = {}
    for item in library['items']:
        uri = canonical(item['uri'])
        if not uri or uri in records:
            raise C.Blocked('Missing or duplicate library URI')
        records[uri] = {'key': item['key'], 'uri': uri, 'csl': item['csl']}
        keys.setdefault(item['key'], []).append(uri)
    rows = []
    def add(pi, a, b, display, uris, kind, errors=None):
        context = C.text(ps[pi])
        row = {'paragraph': pi+1, 'start': a, 'end': b, 'citation': display,
               'context': context, 'previous': C.text(ps[pi-1]) if pi else '',
               'next': C.text(ps[pi+1]) if pi+1 < start else '',
               'uris': list(dict.fromkeys(uris)), 'kind': kind, 'mapping_errors': errors or []}
        for uri in row['uris']:
            if uri not in records:
                row['mapping_errors'].append('Native item absent from selected library: '+uri)
        rows.append(row)
    for item in inventory['occurrences']:
        uris = []
        errors = []
        for key in item['keys']:
            if len(keys.get(key, [])) != 1:
                errors.append('Ambiguous library key: '+key)
            else:
                uris.append(keys[key][0])
        if item['status'] != 'resolved':
            errors.append(item.get('reason', item['status']))
        add(item['paragraph'], item['start'], item['end'], item['text'], uris, 'static', errors)
        rows[-1]['candidate_references']=[{**r,'candidate_uris':keys.get(r.get('key'),[])} for r in item.get('candidate_references',[])]
    pindex = {p:i for i,p in enumerate(ps[:start])}
    for field in C.fields(root):
        if 'data' not in field:
            continue
        para = next((n for n in field['begin'].iterancestors() if n.tag == C.W+'p'), None)
        if para not in pindex:
            continue
        positions = {}; offset = 0
        for n in para.iter(C.W+'t'):
            if not C.deleted(n):
                positions[n] = offset; offset += len(n.text or '')
        nodes = [n for n in field['nodes'] if n in positions]
        errors = []
        uris = []
        for item in field['data'].get('citationItems', []):
            available = [canonical(u) for u in item.get('uris', [])]
            matched = sorted(set(available) & set(records))
            if len(matched) != 1:
                errors.append('Missing/ambiguous canonical native item URI')
            else:
                embedded = C.doi(item.get('itemData', {}).get('DOI',''))
                current = C.doi(records[matched[0]]['csl'].get('DOI',''))
                if embedded and current and embedded != current:
                    errors.append('Embedded native DOI conflicts with current library DOI')
            uris.append(matched[0] if len(matched)==1 else (available[0] if available else ''))
        if not nodes:
            errors.append('Empty or unsupported native result')
        a = positions[nodes[0]] if nodes else 0
        b = positions[nodes[-1]]+len(nodes[-1].text or '') if nodes else a
        add(pindex[para], a, b, field['text'], uris, 'native', errors)
    rows.sort(key=lambda r:(r['paragraph'], r['start']))
    duplicates = Counter()
    for row in rows:
        # Paragraph numbers may move. Context, span, identity and duplicate ordinal may not.
        identity = {k:row[k] for k in ('context','previous','next','start','end','uris','kind')}
        sig = digest(identity); duplicates[sig] += 1
        row['id'] = digest([sig, duplicates[sig]])[:24]
    evidence = []
    for uri, item in records.items():
        abstract = clean(item['csl'].get('abstract'))
        if abstract:
            evidence.append({'id':'abstract-'+digest(uri)[:16], 'uri':uri, 'kind':'abstract',
                             'source':'Zotero library abstract (not independently publisher-verified)',
                             'identity_verified':True, 'identity_basis':'Attached to this canonical Zotero item in the read-only snapshot',
                             'pages':[{'page':'abstract','text':abstract}]})
    warnings = ['Only supported main-body citations inventoried; undetected formats are not certified.']
    if inventory['other_parts']:
        warnings.append('Footnotes/endnotes/headers/footers not content-reviewed: '+', '.join(inventory['other_parts']))
    if root.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo', namespaces=C.NS):
        warnings.append('Tracked changes present: visible nondeleted text only; no revisions accepted.')
    return {'schema':VERSION, 'source':str(Path(source).resolve()), 'source_sha256':C.digest(source),
            'records':records, 'occurrences':rows, 'evidence':evidence, 'warnings':warnings,
            'references':inventory['references'],'structural_issues':inventory.get('structural_issues',[]),
            'workload':{'locations':len(rows),'cited_works':len({u for r in rows for u in r['uris']}),
                        'library_works':len(records),'abstracts':len(evidence),
                        'identity_review_locations':sum(bool(r['mapping_errors']) for r in rows),
                        'duplicate_number_groups':len(inventory.get('structural_issues',[]))}}


def add_evidence(packet, manifest):
    """Import local PDF or reviewed text, never treat a URL attachment as a file."""
    result = json.loads(json.dumps(packet))
    for entry in manifest:
        uri = canonical(entry['uri'])
        if uri not in packet['records']:
            raise C.Blocked('Evidence item is outside this library')
        kind = entry['kind']
        if kind not in {'abstract','fulltext','excerpt','metadata'}:
            raise C.Blocked('Unsupported evidence kind')
        if entry.get('identity_verified') and not entry.get('identity_basis','').strip():
            raise C.Blocked('Evidence identity needs a stated basis')
        record = {k:entry[k] for k in ('kind','source','identity_verified','identity_basis') if k in entry}
        record['uri'] = uri
        if entry.get('path'):
            path = Path(entry['path']).resolve()
            if path.suffix.lower() != '.pdf' or kind != 'fulltext':
                raise C.Blocked('Only local PDF files supported by path import')
            from pypdf import PdfReader
            reader = PdfReader(path)
            record.update(source=str(path), file_sha256=C.digest(path), pages=[
                {'page':str(i+1), 'text':page.extract_text() or ''} for i,page in enumerate(reader.pages)])
            if sum(len(clean(p['text'])) for p in record['pages']) < 80:
                raise C.Blocked('PDF has insufficient extractable text; OCR/visual review needed')
        else:
            record['pages'] = entry['pages']
        pages = record['pages']
        if not pages or any(not str(p.get('page','')).strip() or not isinstance(p.get('text'),str) for p in pages):
            raise C.Blocked('Evidence requires page/section labels and text')
        if len({str(p['page']) for p in pages}) != len(pages):
            raise C.Blocked('Duplicate evidence page labels')
        record['id'] = 'evidence-'+digest(record)[:20]
        if all(e['id']!=record['id'] for e in result['evidence']):
            result['evidence'].append(record)
    return result


def fingerprint(packet, row, decision):
    uris = set(row['uris']) | set(decision.get('candidates', []))
    uris.update(u for r in row.get('candidate_references',[]) for u in r.get('candidate_uris',[]))
    evidence = [e for e in packet['evidence'] if e['uri'] in uris]
    content = {k:row[k] for k in ('context','previous','next','start','end','uris','mapping_errors')}
    content['candidate_references']=row.get('candidate_references',[])
    values = [content, {u:packet['records'].get(u) for u in sorted(uris)}, evidence, VERSION]
    # An unresolved search must be reconsidered when new candidate evidence arrives.
    if decision.get('status') in {'insufficient','suspected_mismatch','source_conflict'}:
        values.append(digest([packet['records'],packet['evidence']]))
    return digest(values)


def validate_decision(packet, row, decision):
    if decision.get('status') not in STATUSES or not decision.get('reason','').strip():
        raise C.Blocked('Decision needs a valid status and rationale')
    claim = clean(decision.get('claim',''))
    if not claim or claim not in clean(row['context']):
        raise C.Blocked('Claim must be a verbatim span from this paragraph')
    if row['mapping_errors'] and decision['status'] != 'insufficient':
        raise C.Blocked('Resolve identity mapping before judging support')
    candidates = decision.get('candidates', [])
    if any(u not in packet['records'] or u in row['uris'] for u in candidates):
        raise C.Blocked('Candidate must be a distinct known item URI')
    evidence_by_id = {e['id']:e for e in packet['evidence']}
    supported_uris = set(); cited_evidence = []
    for proof in decision.get('evidence', []):
        ev = evidence_by_id.get(proof.get('id'))
        if not ev or ev['uri'] not in set(row['uris']) | set(candidates):
            raise C.Blocked('Unknown or unrelated evidence')
        page = next((p for p in ev['pages'] if str(p['page']) == str(proof.get('page'))), None)
        quote = clean(proof.get('quote',''))
        if not page or len(quote)<12 or quote not in clean(page['text']):
            raise C.Blocked('Evidence quote not found at the stated page/section')
        if ev.get('identity_verified') and ev['kind'] != 'metadata':
            supported_uris.add(ev['uri']); cited_evidence.append(ev)
    status = decision['status']
    if status in {'supported','partial','contradicted','suspected_mismatch','source_conflict'}:
        if not supported_uris.intersection(row['uris']):
            raise C.Blocked('Content judgment requires identity-checked current-source evidence')
    if status == 'source_conflict':
        proofs = decision.get('evidence', [])
        stances = {p.get('stance') for p in proofs if evidence_by_id[p['id']]['uri'] in row['uris']
                   and evidence_by_id[p['id']].get('identity_verified')
                   and evidence_by_id[p['id']]['kind'] in {'fulltext','excerpt'}}
        if not {'support','conflict'} <= stances or len({clean(p['quote']) for p in proofs}) < 2:
            raise C.Blocked('Source conflict requires distinct supporting and conflicting full-text passages')
    if status == 'supported' and not set(row['uris']) <= supported_uris:
        raise C.Blocked('Group needs evidence for each cited item, or use partial and explain roles')
    if candidates and not set(candidates) <= supported_uris:
        raise C.Blocked('Candidate recommendation needs its own content evidence')
    if status == 'suspected_mismatch' and not candidates:
        raise C.Blocked('Mismatch recommendation needs an evidenced candidate')
    if not decision.get('reviewer','').strip() or not decision.get('limitations','').strip():
        raise C.Blocked('Record reviewer and limitations (including abstract-only scope)')
    return sorted({e['kind'] for e in cited_evidence})


def seal(packet, decisions):
    by_id = {r['id']:r for r in packet['occurrences']}; output = []; seen=set()
    for decision in decisions:
        oid = decision['id']
        if oid not in by_id or oid in seen:
            raise C.Blocked('Unknown or duplicate occurrence review')
        seen.add(oid); d=dict(decision)
        d['evidence_levels'] = validate_decision(packet, by_id[oid], d)
        d['fingerprint'] = fingerprint(packet, by_id[oid], d)
        output.append(d)
    return {'schema':VERSION, 'reviews':output}


def report(packet, reviews):
    if C.digest(packet['source']) != packet['source_sha256']:
        raise C.Blocked('Manuscript changed; prepare a new packet before reporting')
    for ev in packet['evidence']:
        if ev.get('file_sha256') and C.digest(ev['source']) != ev['file_sha256']:
            raise C.Blocked('Evidence PDF changed; import its current version')
    old = {d['id']:d for d in reviews.get('reviews', [])}; result=[]; reused=0
    for row in packet['occurrences']:
        decision = old.get(row['id'])
        if decision and decision.get('fingerprint') == fingerprint(packet,row,decision):
            validate_decision(packet,row,decision); reused+=1
            result.append({**row, 'review':decision})
        else:
            result.append({**row, 'review':{'status':'pending','reason':'No current review; absent or changed dependencies'}})
    return {'schema':VERSION, 'source':packet['source'], 'source_sha256':packet['source_sha256'],
            'counts':dict(Counter(r['review']['status'] for r in result)), 'reused_reviews':reused,
            'pending_reviews':len(result)-reused, 'occurrences':result,
            'warnings':packet['warnings'], 'structural_issues':packet.get('structural_issues',[]), 'automatic_replacements':0,
            'judgment_method':'Agent-reviewed evidence; program verifies identity, quoted text and freshness, not scientific entailment.'}


def markdown(result, packet):
    lines=['# 引用内容核查报告', '', '这是证据辅助核查；题名相似度不是正确性结论。没有自动修改正文或 Zotero。', '',
           '结果：'+ '；'.join(LABELS[k]+f' {v}' for k,v in result['counts'].items()), '',
           f"已复用有效核查 {result['reused_reviews']} 处；待核查 {result['pending_reviews']} 处。", '']
    for issue in result.get('structural_issues',[]):
        lines += [f"## 编号冲突 [{issue['number']}]", '', '暂停整体重编号；逐处核查，不能把同号引用统一替换为一篇文献。', '']
        for ref in issue['references']:
            lines.append(f"- {ref['reference_id']}，文末段落 {ref['paragraph']+1}：{ref['text']}")
        lines.append('')
    for row in result['occurrences']:
        d=row['review'];lines += [f"## 段落 {row['paragraph']} · {row['citation']} · {LABELS[d['status']]}", '',
                                 d.get('claim', row['context']), '', d['reason'], '']
        for error in row.get('mapping_errors',[]):lines.append('- 绑定待核查：'+error)
        if row.get('mapping_errors'):
            for ref in row.get('candidate_references',[]):
                lines.append('- 同号候选（尚未选定）：'+ref['text'])
        for uri in row['uris']:
            c=packet['records'].get(uri,{}).get('csl',{})
            lines.append('- 当前文献：'+c.get('title',uri)+'；DOI：'+c.get('DOI','无/未记录'))
        for uri in d.get('candidates',[]):
            lines.append('- 候选文献：'+packet['records'][uri]['csl'].get('title',uri))
        by_id={e['id']:e for e in packet['evidence']}
        for proof in d.get('evidence',[]):
            ev=by_id[proof['id']]
            lines.append(f"- 证据：{ev['kind']}；{ev['source']}；页/节 {proof['page']}：{proof['quote']}")
        if d.get('evidence_levels'):lines.append('- 证据层级：'+', '.join(d['evidence_levels']))
        if d.get('limitations'):lines.append('- 限制：'+d['limitations'])
        lines.append('')
    lines += ['## 覆盖限制', '']+['- '+s for s in result['warnings']]
    return '\n'.join(lines)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--source',required=True);p.add_argument('--library',required=True);p.add_argument('--config');p.add_argument('--output',required=True)
    p=sub.add_parser('evidence');p.add_argument('--packet',required=True);p.add_argument('--manifest',required=True);p.add_argument('--output',required=True)
    p=sub.add_parser('review');p.add_argument('--packet',required=True);p.add_argument('--decisions',required=True);p.add_argument('--output',required=True)
    p=sub.add_parser('report');p.add_argument('--packet',required=True);p.add_argument('--reviews',required=True);p.add_argument('--output',required=True);p.add_argument('--markdown')
    a=parser.parse_args()
    from check_update import require_supported
    require_supported()
    if a.command=='prepare':out=prepare(a.source,C.read_json(a.library),C.read_json(a.config) if a.config else {})
    else:
        packet=C.read_json(a.packet)
        if a.command=='evidence':out=add_evidence(packet,C.read_json(a.manifest))
        elif a.command=='review':out=seal(packet,C.read_json(a.decisions))
        else:
            out=report(packet,C.read_json(a.reviews))
            if a.markdown:
                if Path(a.markdown).exists() or Path(a.markdown).resolve()==Path(a.output).resolve():raise C.Blocked('Report path exists or aliases output')
                Path(a.markdown).write_text(markdown(out,packet),encoding='utf-8')
    fresh_write(a.output,out)
    print(json.dumps({'command':a.command,'output':a.output,'workload':out.get('workload'),'counts':out.get('counts')},ensure_ascii=False))


if __name__=='__main__':main()
