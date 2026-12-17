"""Validate agent-reviewed preliminary identities and collect all localized blockers.

No automatic web search, scientific inference, replacement or renumbering.
"""
import argparse,json
from pathlib import Path
import citations as C
import content_audit as A


def assess(packet,decisions):
    if C.digest(packet['source'])!=packet['source_sha256']:raise C.Blocked('Conflict packet source changed')
    rows={r['id']:r for r in packet['occurrences']};by={};evidence={e['id']:e for e in packet['evidence']}
    for d in decisions:
        if d.get('id') not in rows or d['id'] in by:raise C.Blocked('Unknown or duplicate conflict decision')
        if d.get('outcome') not in ('unchanged','resolved','unresolved') or not d.get('reason') or not d.get('reviewer'):raise C.Blocked('Outcome, reason and reviewer required')
        row=rows[d['id']];potential={u for r in row.get('candidate_references',[]) for u in r.get('candidate_uris',[])}|set(row['uris'])
        if d['outcome']=='unchanged' and row['mapping_errors']:raise C.Blocked('An ambiguous identity cannot be left as verified unchanged')
        if d['outcome']=='resolved':
            selected=d.get('selected_uris',[])
            if not selected or len(selected)!=len(set(selected)) or not set(selected)<=potential:raise C.Blocked('Selection must contain distinct known candidate identities')
            if d.get('unique_match') is not True:raise C.Blocked('Preliminary selection needs a stated unique match')
            assessments=d.get('candidate_assessments',[])
            if len(assessments)!=len(potential) or {x.get('uri') for x in assessments}!=potential:raise C.Blocked('Review all candidate identities, not only the preferred one')
            for x in assessments:
                expected='selected' if x['uri'] in selected else 'not_match'
                if x.get('result')!=expected or not x.get('reason'):raise C.Blocked('Plausible/unavailable competing candidates must remain unresolved')
            supported=set()
            for proof in d.get('evidence',[]):
                ev=evidence.get(proof.get('id'))
                if not ev or ev['uri'] not in potential or not ev.get('identity_verified') or ev['kind'] not in ('abstract','excerpt','fulltext'):raise C.Blocked('Selection needs identity-checked content; keywords/metadata alone are insufficient')
                if ev.get('file_sha256') and C.digest(ev['source'])!=ev['file_sha256']:raise C.Blocked('Evidence file changed')
                page=next((p for p in ev['pages'] if str(p['page'])==str(proof.get('page'))),None);quote=A.clean(proof.get('quote',''))
                if not page or len(quote)<12 or quote not in A.clean(page['text']):raise C.Blocked('Selection quote not found in source')
                supported.add(ev['uri'])
            if not potential<=supported:raise C.Blocked('Every compared candidate needs content evidence or remain unresolved')
            if not d.get('limitations'):raise C.Blocked('Record limits of preliminary identity review')
        by[d['id']]=d
    pending=[k for k in rows if k not in by];unresolved=[k for k,d in by.items() if d['outcome']=='unresolved']
    marks=[];missing=[]
    for oid in unresolved:
        row=rows[oid];d=by[oid];code=d.get('error_code','E_CITATION_UNRESOLVED')
        marks.append({'paragraph':row['paragraph']-1,'start':row['start'],'end':row['end'],'text':row['citation'],'role':'citation','error_code':code,'reason':d['reason'],'occurrence_id':oid})
        refs=list(row.get('candidate_references',[]))
        if not refs:
            keys={packet['records'][u]['key'] for u in row['uris'] if u in packet['records']}
            refs=[r for r in packet.get('references',[]) if r.get('key') in keys]
        if not refs:missing.append({'occurrence_id':oid,'reason':'No matching bibliography row exists; cannot mark an invented entry'})
        for ref in refs:
            marks.append({'paragraph':ref['paragraph'],'start':0,'end':0,'text':'','role':'reference','error_code':code,'reason':d['reason'],'reference_id':ref['reference_id']})
    # A duplicate number with no body occurrence is still a bibliography blocker.
    referenced={r['reference_id'] for row in rows.values() for r in row.get('candidate_references',[])}
    bib_only=[]
    for issue in packet.get('structural_issues',[]):
        if not any(r['reference_id'] in referenced for r in issue['references']):
            bib_only.append(issue)
            for r in issue['references']:marks.append({'paragraph':r['paragraph'],'start':0,'end':0,'text':'','role':'reference','error_code':'E_BIBLIOGRAPHY_CONFLICT','reason':'Duplicate bibliography labels without a resolved body location','reference_id':r['reference_id']})
    root,_=C.load_doc(packet['source']);ps=list(root.find(C.W+'body').iter(C.W+'p'))
    unique={}
    for mark in marks:
        if mark['role']=='reference':mark.update(text=C.text(ps[mark['paragraph']]),end=len(C.text(ps[mark['paragraph']])))
        key=(mark['paragraph'],mark['start'],mark['end']);unique.setdefault(key,mark)
    ready=not(pending or unresolved or bib_only)
    return {'schema':1,'status':'identity_review_complete' if ready else 'blocked_after_review' if not pending else 'review_incomplete',
            'source':packet['source'],'source_sha256':packet['source_sha256'],'reviewed_locations':len(by),'total_locations':len(rows),'pending_ids':pending,
            'unresolved_ids':unresolved,'bibliography_only_issues':bib_only,'missing_reference_targets':missing,'decisions':decisions,
            'identity_preparation_permitted':ready,'automatic_replacements':0,
            'coverage_warnings':packet.get('warnings',[]),'scope':'Detected supported locations only; verify excluded stories before claiming a whole-document check.',
            'evidence_scope':'Agent-reviewed preliminary identity only; not scientific support certification.',
            'mark_plan':{'schema':1,'reviewed':True,'source':packet['source'],'source_sha256':packet['source_sha256'],'marks':list(unique.values())}}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--packet',required=True);p.add_argument('--decisions',required=True);p.add_argument('--output',required=True);p.add_argument('--mark-plan',required=True);a=p.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        paths=[Path(a.packet).resolve(),Path(a.decisions).resolve(),Path(a.output).resolve(),Path(a.mark_plan).resolve()]
        if len(set(paths))!=4 or paths[2].exists() or paths[3].exists():raise C.Blocked('Use fresh distinct output paths')
        r=assess(C.read_json(a.packet),C.read_json(a.decisions));C.dump(a.output,r);C.dump(a.mark_plan,r['mark_plan'])
        print(json.dumps({k:r[k] for k in ('status','reviewed_locations','total_locations','identity_preparation_permitted')},ensure_ascii=False))
        return 0 if r['identity_preparation_permitted'] else 2
    except (C.Blocked,OSError,ValueError) as exc:p.exit(2,'BLOCKED: '+str(exc)+'\n')


if __name__=='__main__':raise SystemExit(main())
