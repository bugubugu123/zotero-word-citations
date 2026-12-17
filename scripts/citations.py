"""Conservative Zotero/DOCX prototype. No library writes, no desktop automation.

The native Word/Zotero Refresh step is deliberately external and mandatory.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, re, secrets, unicodedata, urllib.request, zipfile
from collections import Counter
from pathlib import Path
from lxml import etree as E

WNS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
W = '{' + WNS + '}'
NS = {'w': WNS}
XML = '{http://www.w3.org/XML/1998/namespace}'
CP = '{http://schemas.openxmlformats.org/officeDocument/2006/custom-properties}'
VT = '{http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes}'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
CT = '{http://schemas.openxmlformats.org/package/2006/content-types}'
NUM = re.compile(r'[\[［【]\s*(\d+(?:\s*[-–—－,，、;；]\s*\d+)*)\s*[\]］】]')
YEAR = re.compile(r'\b(?:18|19|20)\d{2}[a-z]?\b')
AUTHOR = re.compile(r'[（(]([^()（）]*(?:18|19|20)\d{2}[a-z]?[^()（）]*)[)）]')
DOI = re.compile(r'10\.\d{4,9}/[^\s<>]+', re.I)
SCHEMA = 'https://github.com/citation-style-language/schema/raw/master/csl-citation.json'

class Blocked(ValueError): pass

def read_json(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p, data):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s): return re.sub(r'[^\w\u3400-\u9fff]', '', unicodedata.normalize('NFKC', s).casefold())
def doi(s):
    m = DOI.search(s or '')
    if not m: return ''
    v = m.group().rstrip('.,;，。；')
    while v.endswith(')') and v.count(')') > v.count('('): v = v[:-1]
    return v.casefold()
def deleted(n): return any(a.tag in (W+'del', W+'moveFrom') for a in n.iterancestors())
def text(n): return ''.join(t.text or '' for t in n.iter(W+'t') if not deleted(t))
def xml(n): return E.tostring(n, xml_declaration=True, encoding='UTF-8', standalone=True)
def load_doc(p):
    with zipfile.ZipFile(p) as z:
        if z.testzip(): raise Blocked('Invalid ZIP package')
        entries = {n: z.read(n) for n in z.namelist()}
    return E.fromstring(entries['word/document.xml']), entries
def save_doc(output, root, entries, source=None):
    out = Path(output).resolve()
    if source and out == Path(source).resolve(): raise Blocked('Use a working copy; in-place commit is a separate controlled step')
    if out.exists(): raise Blocked('Output exists; choose a fresh path')
    out.parent.mkdir(parents=True, exist_ok=True)
    entries = dict(entries); entries['word/document.xml'] = xml(root)
    temp = out.with_suffix('.tmp-' + secrets.token_hex(4))
    try:
        with zipfile.ZipFile(temp, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, b in entries.items(): z.writestr(n, b)
        temp.replace(out)
    finally:
        if temp.exists(): temp.unlink()

def fields(root):
    """Complex nested fields; each outer field sees nested result text too."""
    stack, found = [], []
    for n in root.iter():
        if deleted(n): continue
        if n.tag == W+'fldSimple':
            found.append({'code': n.get(W+'instr',''), 'nodes': list(n.iter(W+'t')), 'begin': n})
        elif n.tag == W+'fldChar':
            t = n.get(W+'fldCharType')
            if t == 'begin': stack.append({'code':'', 'nodes':[], 'begin':n, 'result':False,'controls':[n]})
            elif t == 'separate' and stack: stack[-1]['result'] = True; stack[-1]['controls'].append(n)
            elif t == 'end':
                if not stack: raise Blocked('Unbalanced field end')
                stack[-1]['controls'].append(n);found.append(stack.pop())
        elif n.tag == W+'instrText' and stack: stack[-1]['code'] += n.text or '';stack[-1]['controls'].append(n)
        elif n.tag == W+'t':
            for f in stack:
                if f['result']: f['nodes'].append(n)
    if stack: raise Blocked('Unclosed fields')
    for f in found:
        f['text'] = ''.join(n.text or '' for n in f['nodes'])
        if 'ADDIN ZOTERO_ITEM' in f['code']:
            try: f['data'] = json.JSONDecoder().raw_decode(f['code'][f['code'].index('{'):])[0]
            except Exception as e: raise Blocked('Invalid Zotero field JSON') from e
    return found

def boundaries(root, heading=None, end_heading=None):
    body = root.find(W+'body'); ps = list(body.iter(W+'p'))
    names = {norm(heading)} if heading else {'references','reference','bibliography','参考文献'}
    hits = [i for i,p in enumerate(ps) if norm(text(p)) in names]
    if len(hits) != 1: raise Blocked('Need one unambiguous bibliography heading')
    start = hits[0]; end = len(ps)
    if end_heading:
        hits = [i for i in range(start+1,len(ps)) if text(ps[i]).strip() == end_heading]
        if len(hits) != 1: raise Blocked('End heading not unique')
        end = hits[0]
    else:
        for i in range(start+1,len(ps)):
            st = ps[i].find(W+'pPr/'+W+'pStyle')
            if st is not None and re.match(r'(Heading|标题)\d',st.get(W+'val',''),re.I):
                end=i; break
    return ps, start, end

def expand_numbers(s):
    nums=[]
    for chunk in re.split(r'[,，、;；]', s):
        values=re.split(r'[-–—－]', chunk.strip())
        if not 1 <= len(values) <= 2 or not all(v.strip().isdigit() for v in values): raise Blocked('Invalid numeric citation')
        a=int(values[0]); b=int(values[-1])
        if a<1 or b<a or b-a>500: raise Blocked('Invalid or excessive citation range')
        nums.extend(range(a,b+1))
    return list(dict.fromkeys(nums))

def family_year(item):
    c=item['csl']; authors=c.get('author') or []; dates=c.get('issued',{}).get('date-parts') or [[]]
    return (authors[0].get('family') or authors[0].get('literal') or '') if authors else '', str(dates[0][0]) if dates and dates[0] else ''

def match_reference(s, items, override=None):
    if override:
        hits=[x for x in items if x['key']==override]
        if len(hits)!=1: raise Blocked('Unknown override key: '+override)
        return {'status':'resolved','key':override,'by':'explicit override'}
    d=doi(s)
    hits=[x for x in items if d and doi(x['csl'].get('DOI',''))==d]
    titles=[x for x in items if len(norm(x['csl'].get('title','')))>12 and norm(x['csl']['title']) in norm(s)]
    # An empty library DOI is missing metadata, not contradictory evidence.
    # Retain the existing item identity; a separate reviewed metadata step may fill it.
    if d and not hits and len(titles)==1 and not doi(titles[0]['csl'].get('DOI','')):
        return {'status':'resolved','key':titles[0]['key'],'by':'exact title in reference; library DOI missing',
                'metadata_missing':['DOI'],'reference_doi':d}
    if d and titles and {x['key'] for x in hits}!={x['key'] for x in titles}:
        return {'status':'ambiguous','candidates':sorted({x['key'] for x in hits+titles}),'reason':'DOI and title evidence disagree'}
    method='DOI'
    if not hits and not d:
        hits=[x for x in items if len(norm(x['csl'].get('title','')))>12 and norm(x['csl']['title']) in norm(s)]
        method='exact title in reference'
    if len(hits)==1: return {'status':'resolved','key':hits[0]['key'],'by':method}
    return {'status':'ambiguous' if hits else 'missing','candidates':[x['key'] for x in hits], 'doi':d}

def inventory(source, library, config=None):
    config=config or {}; root, entries=load_doc(source); items=library['items']
    if config.get('input_mode','auto') not in ('auto','numeric','author-year'):raise Blocked('Unknown input_mode')
    fs=fields(root); ps,start,end=boundaries(root,config.get('heading'),config.get('end_heading'))
    refs=[]; number_map={}; overrides=config.get('reference_overrides',{})
    label_pattern=re.compile(r'^\s*(?:[\[［【](\d+)[\]］】]|(\d+)\.)\s*')
    label_counts=Counter(int(m.group(1) or m.group(2)) for p in ps[start+1:end] for m in [label_pattern.match(text(p).strip())] if m)
    for i in range(start+1,end):
        s=text(ps[i]).strip()
        if not s: continue
        m=label_pattern.match(s)
        n=int(m.group(1) or m.group(2)) if m else None
        if ps[i].find(W+'pPr/'+W+'numPr') is not None and n is None:
            state={'status':'unsupported','reason':'Word automatic list numbers require explicit mapping'}
        else: state=match_reference(s,items,(overrides.get(str(n)) if label_counts[n]==1 else None) or overrides.get(s))
        row={'reference_id':'ref-'+str(i),'paragraph':i,'text':s,'number':n,**state}; refs.append(row)
        if n is not None:
            number_map.setdefault(n,[]).append(row)
    issues=[{'type':'duplicate_bibliography_number','number':n,'references':rows,
             'classification':'same_item_repeated' if all(r['status']=='resolved' for r in rows) and len({r['key'] for r in rows})==1 else 'ambiguous_number',
             'action':'review_each_occurrence_before_renumbering'} for n,rows in number_map.items() if len(rows)>1]
    covered={n for f in fs if 'data' in f for n in f['nodes']}
    referenced={r['key'] for r in refs if r['status']=='resolved'}
    candidates=[x for x in items if x['key'] in referenced]
    exceptions=set(config.get('exclude_citations',[])); aliases=config.get('citation_aliases',{})
    occurrences=[]
    for pi,p in enumerate(ps[:start]):
        s=text(p); positions=[]; offset=0
        for n in p.iter(W+'t'):
            if deleted(n): continue
            positions.append((offset,offset+len(n.text or ''),n)); offset+=len(n.text or '')
        matches=[]
        mode=config.get('input_mode','auto')
        if mode in ('auto','numeric'): matches += [(m,'numeric') for m in NUM.finditer(s)]
        if mode in ('auto','author-year'): matches += [(m,'author-year') for m in AUTHOR.finditer(s)]
        for m,kind in sorted(matches,key=lambda v:v[0].start()):
            if kind=='author-year' and not YEAR.search(m.group()): continue
            if any(n in covered for a,b,n in positions if a<m.end() and b>m.start()): continue
            row={'paragraph':pi,'start':m.start(),'end':m.end(),'text':m.group(),'kind':kind,'keys':[], 'suppress_author':False}
            if m.group() in exceptions: row['status']='excluded'; occurrences.append(row); continue
            try:
                if kind=='numeric':
                    numbers=expand_numbers(m.group(1)); row['source_numbers']=numbers
                    row['candidate_references']=[r for n in numbers for r in number_map.get(n,[])]
                    duplicates=[n for n in numbers if len(number_map.get(n,[]))>1]
                    if duplicates:raise Blocked('Ambiguous source bibliography numbers: '+', '.join(map(str,duplicates)))
                    for n in numbers:
                        found=number_map.get(n,[]);r=found[0] if len(found)==1 else None
                        if not r or r['status']!='resolved': raise Blocked('Unresolved source reference number '+str(n))
                        row['keys'].append(r['key'])
                elif m.group() in aliases:
                    row['keys']=aliases[m.group()]
                    if YEAR.fullmatch(m.group(1).strip()):
                        if not re.search(r'(?:[A-Z][\w\-’]*(?:\s+(?:and|&)\s+[A-Z][\w\-’]*)?(?:\s+et al\.)?|[\u3400-\u9fff]{2,8}(?:等)?)\s*$',s[:m.start()]):
                            raise Blocked('Year-only alias needs preceding narrative author text')
                        row['suppress_author']=True
                else:
                    previous_author=''
                    for seg in re.split(r'[;；]',m.group(1)):
                        ys=list(YEAR.finditer(seg))
                        if not ys: raise Blocked('Missing author/year')
                        if seg[ys[-1].end():].strip(' ,，') or any(seg[a.end():b.start()].strip(' ,，') for a,b in zip(ys,ys[1:])):raise Blocked('Citation locator/suffix needs native repair; do not drop it')
                        author=seg[:ys[0].start()].strip(' ,，')
                        if not author:
                            pre=s[:m.start()]
                            a=re.search(r'([A-Z][\w\-’]*(?:\s+(?:and|&)\s+[A-Z][\w\-’]*)?(?:\s+et al\.)?|[\u3400-\u9fff]{2,8}(?:等)?)\s*$',pre)
                            if not a: raise Blocked('Year-only text needs explicit citation decision')
                            author=a.group(1); row['suppress_author']=True
                        author=re.split(r'\s+et\s+al\.|\s+(?:and|&)\s+|等',author)[0].strip()
                        for y in ys:
                            if y.group()[-1:].isalpha(): raise Blocked('Year suffix needs explicit citation_aliases mapping')
                            hits=[x for x in candidates if norm(family_year(x)[0])==norm(author) and family_year(x)[1]==y.group()]
                            if len(hits)!=1: raise Blocked('Author/year ambiguous or not found in matched bibliography: '+author+' '+y.group())
                            row['keys'].append(hits[0]['key'])
                if any(k not in {x['key'] for x in items} for k in row['keys']): raise Blocked('Unknown alias key')
                row['status']='resolved'
                if p.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo',namespaces=NS): raise Blocked('Citation paragraph contains tracked changes; use native Word path')
            except Blocked as e: row.update(status='unresolved',reason=str(e),keys=[])
            occurrences.append(row)
    existing=[{'text':f['text'],'keys':[i.get('uris',[''])[0].rsplit('/',1)[-1] for i in f['data']['citationItems']]} for f in fs if 'data' in f]
    native_keys={k for f in existing for k in f['keys']}
    used_keys=native_keys|{k for o in occurrences if o['status']=='resolved' for k in o['keys']}
    possible={r['key'] for o in occurrences if o['status']=='unresolved' for r in o.get('candidate_references',[]) if r.get('key')}
    comparison={'library_not_in_native_fields':[{'key':x['key'],'title':x['csl'].get('title','')} for x in items if x['key'] not in native_keys], 'library_not_matched_in_body':[{'key':x['key'],'title':x['csl'].get('title','')} for x in items if x['key'] not in used_keys], 'uncited_reference_keys':sorted(referenced-used_keys-possible),'possibly_cited_reference_keys':sorted(possible-used_keys)}
    return {'schema':1,'source':str(Path(source).resolve()),'sha256':digest(source),'library_sha256':hashlib.sha256(json.dumps(library,sort_keys=True).encode()).hexdigest(),'config':config,'references':refs,'structural_issues':issues,'occurrences':occurrences,'existing':existing,'comparison':comparison,'bibliography_fields':sum('ADDIN ZOTERO_BIBL' in f['code'] for f in fs),'other_parts':[n for n in entries if re.match(r'word/(footnotes|endnotes|header|footer)',n)]}

def make_run(value=None, rpr=None, tag='t', attrs=None):
    r=E.Element(W+'r')
    if rpr is not None:r.append(copy.deepcopy(rpr))
    n=E.SubElement(r,W+tag)
    for k,v in (attrs or {}).items():n.set(W+k,v)
    if value is not None: n.text=value;n.set(XML+'space','preserve')
    return r
def make_field(code, display, rpr=None):
    return [make_run(rpr=rpr,tag='fldChar',attrs={'fldCharType':'begin'}),make_run(' '+code+' ',rpr,'instrText'),make_run(rpr=rpr,tag='fldChar',attrs={'fldCharType':'separate'}),make_run(display,rpr),make_run(rpr=rpr,tag='fldChar',attrs={'fldCharType':'end'})]
def replace_span(p,start,end,expected,factory):
    if text(p)[start:end]!=expected:raise Blocked('Source anchor changed')
    hits=[];pos=0
    for t in p.iter(W+'t'):
        if deleted(t):continue
        s=t.text or ''; a=pos;pos+=len(s)
        if a<end and pos>start: hits.append((t,a,s))
    if not hits:raise Blocked('Empty replacement')
    runs=[t.getparent() for t,a,s in hits];parent=runs[0].getparent()
    # lastRenderedPageBreak is Word's cached pagination marker, not an authored
    # line/page break. Retain it on the original run while splitting plain text.
    if parent.tag!=W+'p' or any(r.getparent()!=parent or r.tag!=W+'r' or len(r.findall(W+'t'))!=1 or any(n.tag not in (W+'t',W+'rPr',W+'lastRenderedPageBreak') for n in r) for r in runs): raise Blocked('Unsupported wrapped/complex citation runs; preserve and use native Word path')
    rpr=runs[0].find(W+'rPr'); at=parent.index(runs[0])+1
    first,a,s=hits[0];first.text=s[:start-a];first.set(XML+'space','preserve')
    tail=''
    for j,(t,a,s) in enumerate(hits):
        if j:t.text=''
        if a+len(s)>end:tail=s[end-a:]
    nodes=factory(rpr)
    if tail:nodes.append(make_run(tail,runs[-1].find(W+'rPr')))
    for n in nodes:parent.insert(at,n);at+=1

def set_style(entries,style,locale='en-US'):
    if not style.startswith('http://www.zotero.org/styles/'):raise Blocked('Use an explicit Zotero CSL style URI')
    custom=E.fromstring(entries['docProps/custom.xml']) if 'docProps/custom.xml' in entries else E.Element(CP+'Properties',nsmap={None:CP[1:-1],'vt':VT[1:-1]})
    old=[p for p in custom if p.get('name','').startswith('ZOTERO_PREF')]
    data=None
    if old:
        def key(p):
            m=re.search(r'_(\d+)$',p.get('name',''));return int(m.group(1)) if m else 0
        raw=''.join(''.join(p.itertext()) for p in sorted(old,key=key))
        try:data=E.fromstring(raw.encode())
        except E.XMLSyntaxError:raise Blocked('Unrecognized Zotero preferences; do not replace silently')
    if data is None:
        data=E.Element('data',{'data-version':'3','zotero-version':'7.0'})
        E.SubElement(data,'session',id=secrets.token_hex(4)); E.SubElement(data,'style')
        prefs=E.SubElement(data,'prefs');E.SubElement(prefs,'pref',name='fieldType',value='Field')
    st=data.find('style')
    if st is None:st=E.SubElement(data,'style')
    st.attrib.update({'id':style,'locale':locale,'hasBibliography':'1','bibliographyStyleHasBeenSet':'0'})
    for p in old:custom.remove(p)
    pid=max([int(p.get('pid','1')) for p in custom]+[1])+1;value=E.tostring(data,encoding='unicode')
    for i in range(0,len(value),240):
        p=E.SubElement(custom,CP+'property',fmtid='{D5CDD505-2E9C-101B-9397-08002B2CF9AE}',pid=str(pid),name='ZOTERO_PREF_'+str(i//240+1));pid+=1
        E.SubElement(p,VT+'lpwstr').text=value[i:i+240]
    entries['docProps/custom.xml']=xml(custom)
    for path,ns,tag,match,attrs in [('[Content_Types].xml',CT,'Override','PartName',{'PartName':'/docProps/custom.xml','ContentType':'application/vnd.openxmlformats-officedocument.custom-properties+xml'}),('_rels/.rels',REL,'Relationship','Type',{'Type':'http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties','Target':'docProps/custom.xml'})]:
        tree=E.fromstring(entries[path])
        if not any(n.get(match)==attrs[match] for n in tree):
            attrs=dict(attrs)
            if tag=='Relationship':
                used={n.get('Id') for n in tree};k=1
                while 'rIdZWC'+str(k) in used:k+=1
                attrs['Id']='rIdZWC'+str(k)
            E.SubElement(tree,ns+tag,attrs);entries[path]=xml(tree)

def apply_plan(plan,library,output,style,locale='en-US',bibliography='auto'):
    source=plan['source']
    if digest(source)!=plan['sha256']:raise Blocked('Source changed since plan')
    if hashlib.sha256(json.dumps(library,sort_keys=True).encode()).hexdigest()!=plan['library_sha256']:raise Blocked('Library snapshot changed since plan')
    if inventory(source,library,plan.get('config',{}))['structural_issues']:raise Blocked('Duplicate bibliography numbers require per-location identity review before conversion')
    if any(o['status']=='unresolved' for o in plan['occurrences']):raise Blocked('Unresolved citations remain')
    if any(o['status']=='excluded' for o in plan['occurrences']) and bibliography=='auto':raise Blocked('Manual exclusions need preserve bibliography mode; numeric renumbering with manual exclusions needs a reviewed policy')
    if bibliography=='preserve':raise Blocked('Prototype conversion supports automatic bibliography only; preserve/manual mode is audit-only')
    root,entries=load_doc(source);cfg=plan['config'];ps,start,end=boundaries(root,cfg.get('heading'),cfg.get('end_heading'));bykey={x['key']:x for x in library['items']}
    # Word templates often carry empty notes/headers and PAGE-only footers.
    # Inspect the actual source parts, not a caller-edited inventory list.
    blocked=unsupported_extra_stories(entries)
    if blocked:raise Blocked('Extra Word stories need review before conversion: '+', '.join(blocked))
    if not plan['occurrences'] and plan['existing']:
        if plan['bibliography_fields']!=1:raise Blocked('Existing citations need one managed bibliography before an automatic style switch')
        set_style(entries,style,locale);save_doc(output,root,entries,source);return
    if plan['existing']:raise Blocked('Mixed existing fields and static citations: audit supported; conversion needs native repair')
    if not any(o['status']=='resolved' for o in plan['occurrences']):raise Blocked('No resolved citations; do not replace the bibliography')
    if any(r['status']!='resolved' for r in plan['references']):raise Blocked('Unmatched bibliography entries need explicit handling before automatic replacement')
    unused=plan.get('comparison',{}).get('uncited_reference_keys',[])
    if unused and not cfg.get('allow_drop_uncited_references'):raise Blocked('Uncited bibliography entries would disappear; review comparison and explicitly allow_drop_uncited_references or use native bibliography editing')
    for o in sorted((x for x in plan['occurrences'] if x['status']=='resolved'),key=lambda x:(x['paragraph'],x['start']),reverse=True):
        its=[]
        for k in o['keys']:
            item=bykey[k];uri=item['uri']
            if not re.fullmatch(r'https?://zotero.org/(users/(?:local/)?[^/]+|groups/\d+)/items/[A-Z0-9]+',uri):raise Blocked('Invalid canonical item URI')
            it={'id':k,'uris':[uri],'itemData':item['csl']}
            if o['suppress_author']:it['suppress-author']=True
            its.append(it)
        data={'citationID':secrets.token_hex(5),'properties':{'formattedCitation':o['text'],'plainCitation':o['text'],'noteIndex':0},'citationItems':its,'schema':SCHEMA}
        code='ADDIN ZOTERO_ITEM CSL_CITATION '+json.dumps(data,ensure_ascii=False,separators=(',',':'))
        replace_span(ps[o['paragraph']],o['start'],o['end'],o['text'],lambda rp:make_field(code,o['text'],rp))
    body=root.find(W+'body');refps=ps[start+1:end]
    if any(p.getparent()!=body for p in refps):raise Blocked('Complex bibliography structure')
    if any(p.xpath('.//w:ins|.//w:del|.//w:drawing|.//w:fldChar|.//w:bookmarkStart',namespaces=NS) for p in refps):raise Blocked('Bibliography has protected structures')
    if not refps:raise Blocked('Empty bibliography')
    first=refps[0];last=refps[-1]
    # One bibliography field spanning its existing paragraphs, pending native refresh.
    pref=first.find(W+'pPr');idx=1 if pref is not None else 0
    nodes=make_field('ADDIN ZOTERO_BIBL {"uncited":[],"omitted":[],"custom":[]} CSL_BIBLIOGRAPHY','')
    for n in reversed(nodes[:3]):first.insert(idx,n)
    last.append(nodes[-1]);set_style(entries,style,locale);save_doc(output,root,entries,source)

def unsupported_extra_stories(entries):
    """Permit only empty story containers or plain PAGE-only headers/footers.

    Their ZIP entries are preserved byte-for-byte during static conversion.
    Notes with authored content, non-page fields, images and wrapped content
    stay outside the batch route, even when they have no recognizable citation.
    """
    blocked=[]
    for name,raw in entries.items():
        if not re.fullmatch(r'word/(?:footnotes|endnotes|header\d*|footer\d*)\.xml',name):continue
        try:
            tree=E.fromstring(raw);fs=fields(tree)
            forbidden=tree.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo|.//w:drawing|.//w:object|.//w:pict|.//w:altChunk|.//w:txbxContent|.//w:sdt|.//w:hyperlink|.//w:sym|.//w:delText',namespaces=NS)
            note=name in ('word/footnotes.xml','word/endnotes.xml')
            other_text=any((n.text or '').strip() for n in tree.iter() if n.tag not in (W+'t',W+'instrText'))
            if forbidden or other_text or (note and fs) or any(f['code'].strip().upper()!='PAGE' for f in fs):
                blocked.append(name);continue
            result_nodes={n for f in fs for n in f['nodes']}
            if any((n.text or '').strip() for n in tree.iter(W+'t') if n not in result_nodes):blocked.append(name)
        except (E.XMLSyntaxError,Blocked):blocked.append(name)
    return blocked

def snapshot(collection,output,base='http://127.0.0.1:23119/api/users/0'):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def get(path):
        with opener.open(base+path,timeout=15) as r:return json.load(r)
    def pages(path):
        a=[];start=0
        while True:
            page=get(path+('?' if '?' not in path else '&')+f'limit=100&start={start}');a+=page
            if len(page)<100:return a
            start+=len(page)
    cols=pages('/collections');hits=[c for c in cols if c['key']==collection or c['data']['name']==collection]
    if len(hits)!=1:raise Blocked('Collection is missing or ambiguous')
    key=hits[0]['key'];raw=pages('/collections/'+key+'/items/top');out=[]
    for x in raw:
        if x['data']['itemType'] in ('attachment','note','annotation'):continue
        c=get('/items/'+x['key']+'?format=csljson')
        if isinstance(c,dict) and 'items' in c:c=c['items']
        if isinstance(c,list):c=c[0]
        uri=c.get('id','')
        if not uri.startswith('http'):uri=x.get('links',{}).get('alternate',{}).get('href','')
        if uri.startswith('https://www.zotero.org/'):uri='http://zotero.org/'+uri.split('https://www.zotero.org/',1)[1]
        out.append({'key':x['key'],'uri':uri,'csl':c})
    dump(output,{'collection':hits[0]['data']['name'],'collection_key':key,'items':out})
    return {'items':len(out),'output':str(output)}

def inspect_native(source):
    root,entries=load_doc(source);fs=fields(root);native=[f for f in fs if 'data' in f]
    bookmarks={n.get(W+'name') for n in root.iter(W+'bookmarkStart')}
    links=[h for h in root.iter(W+'hyperlink') if h.get(W+'anchor','').startswith('ZWC_')]
    link_fields=[m.group(1) for f in fs for m in [re.search(r'HYPERLINK\s+.*\\l\s+"?(ZWC_[A-Za-z0-9_]+)',f['code'])] if m]
    anchors=[h.get(W+'anchor') for h in links]+link_fields
    font_counts={}
    for f in fs:
        if 'data' not in f and 'ADDIN ZOTERO_BIBL' not in f['code']:continue
        for n in f['nodes']:
            if not (n.text or '').strip():continue
            rf=n.getparent().find(W+'rPr/'+W+'rFonts');pair=(rf.get(W+'eastAsia','inherited'),rf.get(W+'ascii','inherited'),rf.get(W+'hAnsi','inherited')) if rf is not None else ('inherited',)*3
            key=' | '.join(pair);font_counts[key]=font_counts.get(key,0)+1
    return {'fields':len(native),'item_occurrences':sum(len(f['data']['citationItems']) for f in native),'unique_items':len({i['uris'][0] for f in native for i in f['data']['citationItems']}),'bibliography_fields':sum('ADDIN ZOTERO_BIBL' in f['code'] for f in fs),'internal_link_elements':len(links),'internal_link_fields':len(link_fields),'broken_links':[a for a in anchors if a not in bookmarks],'font_slots_eastAsia_ascii_hAnsi':font_counts,'native_refresh':'not proven by XML inspection','citations':[{'text':f['text'],'keys':[i['uris'][0].rsplit('/',1)[-1] for i in f['data']['citationItems']]} for f in native]}

def verify_plan(plan, candidate):
    """Check identity and surrounding prose independently of rendered citation format."""
    if plan['existing']:raise Blocked('Plan verifier currently handles a static source only')
    old,_=load_doc(plan['source']);new,_=load_doc(candidate);cfg=plan['config']
    expected=[o for o in plan['occurrences'] if o['status']=='resolved']
    native=[f for f in fields(new) if 'data' in f]
    actual=[sorted(i['uris'][0].rsplit('/',1)[-1] for i in f['data']['citationItems']) for f in native]
    identities=actual==[sorted(o['keys']) for o in expected]
    def prose(root, static):
        ps,start,end=boundaries(root,cfg.get('heading'),cfg.get('end_heading'));out=[]
        nodes={n for f in fields(root) if 'data' in f for n in f['nodes']} if not static else set()
        for i,p in enumerate(ps):
            if start<i<end:continue
            if static:
                value=text(p)
                for o in sorted([o for o in expected if o['paragraph']==i],key=lambda o:o['start'],reverse=True):value=value[:o['start']]+value[o['end']:]
            else:value=''.join(n.text or '' for n in p.iter(W+'t') if n not in nodes and not deleted(n))
            if value.strip():out.append(value)
        return out
    unchanged=prose(old,True)==prose(new,False)
    return {'citation_identity_sequence_preserved':identities,'prose_and_appendix_preserved':unchanged,'expected_citations':len(expected),'actual_citations':len(native),'passed':identities and unchanged,'native_refresh':'Must also be observed in Word'}

def main():
    ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='command',required=True)
    a=sp.add_parser('snapshot');a.add_argument('--collection',required=True);a.add_argument('--output',required=True)
    a=sp.add_parser('plan');a.add_argument('--source',required=True);a.add_argument('--library',required=True);a.add_argument('--config');a.add_argument('--output',required=True)
    a=sp.add_parser('apply');a.add_argument('--plan',required=True);a.add_argument('--library',required=True);a.add_argument('--output',required=True);a.add_argument('--style',required=True);a.add_argument('--locale',default='en-US');a.add_argument('--bibliography',default='auto',choices=['auto','preserve'])
    a=sp.add_parser('style');a.add_argument('--source',required=True);a.add_argument('--output',required=True);a.add_argument('--style',required=True);a.add_argument('--locale',default='en-US')
    a=sp.add_parser('audit');a.add_argument('--source',required=True);a.add_argument('--output')
    a=sp.add_parser('verify');a.add_argument('--plan',required=True);a.add_argument('--candidate',required=True);a.add_argument('--output')
    args=ap.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        if args.command=='snapshot':result=snapshot(args.collection,args.output)
        elif args.command=='plan':result=inventory(args.source,read_json(args.library),read_json(args.config) if args.config else {});dump(args.output,result)
        elif args.command=='apply':apply_plan(read_json(args.plan),read_json(args.library),args.output,args.style,args.locale,args.bibliography);result={'output':args.output,'requires':'Word Zotero Refresh and verification'}
        elif args.command=='style':
            root,entries=load_doc(args.source)
            fs=fields(root)
            if not any('data' in f for f in fs):raise Blocked('No native Zotero citation fields')
            if sum('ADDIN ZOTERO_BIBL' in f['code'] for f in fs)!=1:raise Blocked('Style helper needs one managed bibliography; manual bibliography requires native review')
            set_style(entries,args.style,args.locale);save_doc(args.output,root,entries,args.source);result={'output':args.output,'requires':'Word Zotero Refresh'}
        elif args.command=='verify':
            result=verify_plan(read_json(args.plan),args.candidate)
            if args.output:dump(args.output,result)
            if not result['passed']:raise Blocked('Candidate verification failed: '+json.dumps(result))
        else:
            result=inspect_native(args.source)
            if args.output:dump(args.output,result)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (Blocked, OSError, ValueError) as e:ap.exit(2,'BLOCKED: '+str(e)+'\n')

if __name__=='__main__':main()
