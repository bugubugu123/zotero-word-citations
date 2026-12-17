"""Prepare a fully reviewed main-body mixed numeric candidate for native Refresh.

No library writes. Existing citation IDs and non-identity item options survive.
The plan must explicitly bind every native item and every static citation.
"""
import argparse,copy,hashlib,json,re,secrets
from pathlib import Path
from lxml import etree as E
import citations as C

def library_hash(library):
    return hashlib.sha256(json.dumps(library,sort_keys=True).encode()).hexdigest()

def paragraph_of(node):
    return next((a for a in node.iterancestors() if a.tag==C.W+'p'),None)

def field_span(field,p):
    nodes=set(field['nodes']);offset=0;spans=[]
    for t in p.iter(C.W+'t'):
        size=len(t.text or '')
        if t in nodes:spans.append((offset,offset+size))
        offset+=size
    if not spans:raise C.Blocked('Empty citation field result')
    return spans[0][0],spans[-1][1]

def all_numeric(root,ps,end):
    fs=C.fields(root);covered={n for f in fs if 'data' in f for n in f['nodes']};out=[]
    for pi,p in enumerate(ps[:end]):
        offsets=[];off=0
        for t in p.iter(C.W+'t'):
            offsets.append((off,off+len(t.text or ''),t));off+=len(t.text or '')
        for m in C.NUM.finditer(C.text(p)):
            if any(n in covered for a,b,n in offsets if a<m.end() and b>m.start()):continue
            out.append((pi,m.start(),m.end(),m.group()))
    return out

def masked_body(root,heading,end_heading):
    ps,start,end=C.boundaries(root,heading,end_heading);spans={}
    for f in C.fields(root):
        if 'data' in f:
            p=paragraph_of(f['begin']);pi=ps.index(p)
            if pi>=start:raise C.Blocked('Citation inside bibliography')
            spans.setdefault(pi,[]).append(field_span(f,p))
    for pi,a,b,t in all_numeric(root,ps,start):spans.setdefault(pi,[]).append((a,b))
    result=[]
    for pi,p in enumerate(ps[:start+1]):
        s=C.text(p)
        for a,b in sorted(spans.get(pi,[]),reverse=True):s=s[:a]+'<CITATION>'+s[b:]
        result.append(s)
    return result,[C.xml(p) for p in ps[end:]]

def prepare(plan,library,output):
    if plan.get('schema')!=1 or plan.get('reviewed') is not True:raise C.Blocked('Explicit reviewed schema-1 plan required')
    source=Path(plan['source']);output=Path(output)
    if C.digest(source)!=plan['sha256'] or library_hash(library)!=plan['library_sha256']:raise C.Blocked('Source or library snapshot changed')
    if source.with_name('~$'+source.name).exists():raise C.Blocked('Source may be open in Word')
    root,entries=C.load_doc(source);heading=plan.get('heading');end_heading=plan.get('end_heading')
    if root.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo',namespaces=C.NS):raise C.Blocked('Accept/reject revisions in an authorized copy first')
    for name,b in entries.items():
        if name.startswith('word/') and name.endswith('.xml') and name!='word/document.xml' and (b'ZOTERO_' in b or b'ADDIN EN.' in b):raise C.Blocked('Citation outside main body')
    fs=C.fields(root)
    if any('ADDIN EN.' in f['code'] or 'ZOTERO_BIBL' in f['code'] for f in fs):raise C.Blocked('Requires plain bibliography and no EndNote fields')
    ps,start,end=C.boundaries(root,heading,end_heading);body=root.find(C.W+'body')
    old_body,appendix=masked_body(root,heading,end_heading)
    bykey={x['key']:x for x in library['items']}
    def item(key,prior=None):
        if key not in bykey:raise C.Blocked('Unknown target item '+key)
        x=bykey[key];uri=x['uri']
        if not re.fullmatch(r'https?://zotero.org/(users/(?:local/)?[^/]+|groups/\d+)/items/[A-Z0-9]+',uri):raise C.Blocked('Invalid canonical URI')
        v=copy.deepcopy(prior or {});v.update(id=key,uris=[uri],itemData=copy.deepcopy(x['csl']));return v
    references=plan['references'];expected=[(i,C.text(p).strip()) for i,p in enumerate(ps) if start<i<end and C.text(p).strip()]
    if [(r['paragraph'],r['text']) for r in references]!=expected:raise C.Blocked('Bibliography boundaries/text changed')
    nums=[r['number'] for r in references]
    if len(set(nums))!=len(nums) or any(not isinstance(n,int) or n<1 for n in nums):raise C.Blocked('Explicit unique source bibliography numbers required')
    number_keys={r['number']:r['key'] for r in references}
    if len(set(number_keys.values()))!=len(number_keys):raise C.Blocked('Duplicate bibliography identities require review')
    for k in number_keys.values():item(k)
    native=[f for f in fs if 'data' in f];native_plan=plan['native']
    if [f['data']['citationID'] for f in native]!=[x['citation_id'] for x in native_plan]:raise C.Blocked('Incomplete or reordered native plan')
    if len({x['citation_id'] for x in native_plan})!=len(native_plan):raise C.Blocked('Duplicate citation ID')
    for f,row in zip(native,native_plan):
        if not row.get('reason') or f['data']!=row['before']:raise C.Blocked('Native before-data or decision missing')
        if len(row['keys'])!=len(f['data']['citationItems']):raise C.Blocked('Cannot add/drop items in existing groups')
        p=paragraph_of(f['begin'])
        if p not in ps[:start] or p.getparent()!=body:raise C.Blocked('Native citations must be direct main-body paragraphs')
        if f['data'].get('properties',{}).get('custom'):raise C.Blocked('Custom citation requires native review')
        instr=[n for n in f['controls'] if n.tag==C.W+'instrText']
        if not instr or any(paragraph_of(n)!=p for n in f['controls']):raise C.Blocked('Unsupported cross-paragraph citation field')
        data=copy.deepcopy(f['data']);data['citationItems']=[item(k,old) for k,old in zip(row['keys'],data['citationItems'])]
        instr[0].text=' ADDIN ZOTERO_ITEM CSL_CITATION '+json.dumps(data,ensure_ascii=False,separators=(',',':'))+' '
        for n in instr[1:]:n.text=''
    static=plan['static'];actual=all_numeric(root,ps,start)
    if [(x['paragraph'],x['start'],x['end'],x['text']) for x in static]!=actual:raise C.Blocked('Static citation coverage is incomplete')
    # Only explicitly reviewed numeric REF fields may be unwrapped. Other fields
    # and their cross-references remain protected.
    approved=plan.get('reference_fields',[])
    for row in approved:
        hits=[f for f in fs if f['code']==row['code'] and f['text']==row['text'] and paragraph_of(f['begin']) is ps[row['paragraph']]]
        if len(hits)!=1 or not re.match(r'^\s*REF\s',row['code']) or not C.NUM.fullmatch(row['text']):raise C.Blocked('REF field not uniquely reviewed')
        f=hits[0];p=ps[row['paragraph']];a,b=field_span(f,p)
        if (row['paragraph'],a,b,row['text']) not in actual:raise C.Blocked('REF not exactly a planned citation')
        if any(paragraph_of(n)!=p for n in f['controls']):raise C.Blocked('Complex REF field')
        for n in f['controls']:n.getparent().remove(n)
    for row in sorted(static,key=lambda r:(r['paragraph'],r['start']),reverse=True):
        p=ps[row['paragraph']]
        if p.getparent()!=body:raise C.Blocked('Static citation outside direct main body')
        for f in C.fields(root):
            if paragraph_of(f['begin']) is p and f['nodes']:
                a,b=field_span(f,p)
                if a<row['end'] and b>row['start']:raise C.Blocked('Static citation overlaps an unreviewed field')
        numbers=C.expand_numbers(C.NUM.fullmatch(row['text']).group(1))
        if row['keys']!=[number_keys[n] for n in numbers]:raise C.Blocked('Static key/number mapping differs from reviewed bibliography')
        data={'citationID':secrets.token_hex(5),'properties':{'formattedCitation':row['text'],'plainCitation':row['text'],'noteIndex':0},'citationItems':[item(k) for k in row['keys']],'schema':C.SCHEMA}
        C.replace_span(p,row['start'],row['end'],row['text'],lambda rp:C.make_field('ADDIN ZOTERO_ITEM CSL_CITATION '+json.dumps(data,ensure_ascii=False,separators=(',',':')),row['text'],rp))
    refps=ps[start+1:end]
    if not refps or any(p.getparent()!=body or p.xpath('.//w:drawing|.//w:sectPr',namespaces=C.NS) for p in refps):raise C.Blocked('Complex bibliography')
    removed_bookmarks={n.get(C.W+'name') for p in refps for n in p.iter(C.W+'bookmarkStart')}
    for f in C.fields(root):
        if paragraph_of(f['begin']) not in refps:
            m=re.match(r'^\s*(?:REF|PAGEREF|NOTEREF)\s+([^\s]+)',f['code'])
            if m and m.group(1) in removed_bookmarks:raise C.Blocked('Other cross-reference targets removed bibliography bookmark')
    for h in root.iter(C.W+'hyperlink'):
        if h.get(C.W+'anchor') in removed_bookmarks and paragraph_of(h) not in refps:raise C.Blocked('Existing hyperlink targets removed bibliography bookmark')
    used={k for row in native_plan+static for k in row['keys']};uncited=plan['uncited_keys']
    if set(uncited)!=set(number_keys.values())-used:raise C.Blocked('Uncited retention decision incomplete')
    bibdata={'uncited':[[bykey[k]['uri']] for k in uncited],'omitted':[],'custom':[]}
    newp=E.Element(C.W+'p');ppr=refps[0].find(C.W+'pPr')
    if ppr is not None:
        ppr=copy.deepcopy(ppr)
        for n in list(ppr):
            if n.tag==C.W+'numPr':ppr.remove(n)
        newp.append(ppr)
    rpr=next(iter(refps[0].iter(C.W+'rPr')),None)
    # Word/Zotero can omit a zero-length ADDIN field when enumerating fields.
    # A visible sentinel keeps the field discoverable; it must disappear during
    # the required native refresh before this candidate can be delivered.
    for n in C.make_field('ADDIN ZOTERO_BIBL '+json.dumps(bibdata,separators=(',',':'))+' CSL_BIBLIOGRAPHY','[ZWC: bibliography requires Zotero Refresh]',rpr):newp.append(n)
    at=body.index(refps[0])
    for p in refps:body.remove(p)
    body.insert(at,newp)
    new_body,new_appendix=masked_body(root,heading,end_heading)
    if old_body!=new_body or appendix!=new_appendix:raise C.Blocked('Body prose/appendix changed')
    C.set_style(entries,plan['style'],plan.get('locale','zh-CN'))
    C.save_doc(output,root,entries,source)
    return {'status':'candidate_requires_native_refresh','existing_ids_preserved':len(native),'new_citations':len(static),'references_retained':len(references),'uncited_retained':len(uncited),'source_unchanged':C.digest(source)==plan['sha256']}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--library',required=True);ap.add_argument('--output',required=True);ap.add_argument('--report',required=True);a=ap.parse_args()
    from check_update import require_supported
    require_supported()
    if Path(a.report).exists():raise C.Blocked('Report already exists')
    result=prepare(C.read_json(a.plan),C.read_json(a.library),a.output);C.dump(a.report,result);print(json.dumps(result))
if __name__=='__main__':main()
