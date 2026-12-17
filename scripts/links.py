"""Post-Refresh internal links; preserve Zotero codes and visible text exactly."""
import argparse, copy, hashlib, json, re
from lxml import etree as E
import citations as C

def bibliography_match(csl, reference):
    d=C.doi(csl.get('DOI',''));rd=C.doi(reference)
    if d and rd:return d==rd
    title=C.norm(csl.get('title',''));body=C.norm(reference)
    # GB/T 7714-2025 renders standards as number + title, without author/year
    # fields. Require the exact numbered edition, including for long titles.
    if csl.get('type')=='standard' and csl.get('number'):
        numbers=re.findall(r'(?<![\w])[A-Za-z]+(?:/[A-Za-z]+)?\s*\d+(?:\.\d+)*\s*[-—–－]\s*\d{4}(?!\d)',reference)
        return bool(title) and title in body and C.norm(csl['number']) in {C.norm(n) for n in numbers}
    if len(title)>12:return title in body
    # Chinese titles can be short yet specific. Require author and year too;
    # the caller still requires exactly one bibliography target.
    author,year=C.family_year({'csl':csl})
    return (len(re.findall(r'[\u3400-\u9fff]',title))>=6 and title in body
            and bool(author) and C.norm(author) in body and bool(year)
            and year in C.YEAR.findall(reference))

def set_fonts(nodes,cjk_font='宋体',latin_font='Times New Roman'):
    """Word font slots let Latin and Chinese coexist without splitting Unicode text."""
    runs={n.getparent() for n in nodes if n.getparent().tag==C.W+'r'}
    for r in runs:
        rp=r.find(C.W+'rPr')
        if rp is None:rp=E.Element(C.W+'rPr');r.insert(0,rp)
        fonts=rp.find(C.W+'rFonts')
        if fonts is None:fonts=E.Element(C.W+'rFonts');rp.insert(0,fonts)
        for name in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme','csTheme'):
            fonts.attrib.pop(C.W+name,None)
        for name,value in [('ascii',latin_font),('hAnsi',latin_font),('cs',latin_font),('eastAsia',cjk_font)]:fonts.set(C.W+name,value)
    return len(runs)

def normalize_bibliography_indents(entries, paragraphs):
    """Remove direct first-line indents conflicting with the 2025 CSL style.

    Word can retain these from a manual list even after Zotero switches its
    bibliography style to hanging indentation. Other styles/paragraphs stay put.
    """
    prefs=entries.get('docProps/custom.xml',b'')
    if b'china-national-standard-gb-t-7714-2025-' not in prefs:
        return 0
    styles=E.fromstring(entries['word/styles.xml']);changed=0;flattened=set()
    for p in paragraphs:
        prop=p.find(C.W+'pPr')
        if prop is None:continue
        style=prop.find(C.W+'pStyle');direct=prop.find(C.W+'ind')
        if style is None:continue
        matches=styles.xpath('./w:style[@w:styleId=$sid]/w:pPr/w:ind',namespaces=C.NS,sid=style.get(C.W+'val'))
        if not matches or not any(int(n.get(C.W+'hanging','0'))>0 for n in matches):continue
        sid=style.get(C.W+'val')
        definition=matches[0].getparent().getparent()
        # Normal may carry character-unit first-line indentation. Removing only
        # direct indentation leaves that inherited value overriding CSL hanging
        # indentation. Materialize a private bibliography style, isolating it
        # from Normal while retaining inherited size/emphasis and CSL spacing.
        if sid not in flattened and definition.find(C.W+'basedOn') is not None:
            chain=[];seen=set();current=definition
            while current is not None:
                name=current.get(C.W+'styleId')
                if name in seen:raise C.Blocked('Cyclic bibliography style inheritance')
                seen.add(name);chain.insert(0,current)
                parent=current.find(C.W+'basedOn')
                found=styles.xpath('./w:style[@w:styleId=$sid]',namespaces=C.NS,sid=parent.get(C.W+'val')) if parent is not None else []
                current=found[0] if found else None
            private=copy.deepcopy(definition);private_id='ZWC2025_'+sid
            private.set(C.W+'styleId',private_id);private.attrib.pop(C.W+'default',None)
            for tag in ('basedOn','pPr','rPr'):
                for child in list(private.findall(C.W+tag)):private.remove(child)
            private.find(C.W+'name').set(C.W+'val','ZWC GB 2025 Bibliography '+sid)
            for tag in ('pPr','rPr'):
                merged=E.Element(C.W+tag)
                for ancestor in chain:
                    block=ancestor.find(C.W+tag)
                    if block is None:continue
                    for child in block:
                        prior=merged.find(child.tag)
                        if prior is not None:merged.remove(prior)
                        merged.append(copy.deepcopy(child))
                if tag=='pPr':
                    indent=merged.find(C.W+'ind')
                    if indent is not None:
                        for attr in ('firstLine','firstLineChars','hangingChars','leftChars','rightChars'):indent.attrib.pop(C.W+attr,None)
                    jc=merged.find(C.W+'jc')
                    if jc is None:jc=E.SubElement(merged,C.W+'jc')
                    jc.set(C.W+'val','left')
                    if merged.find(C.W+'keepLines') is None:E.SubElement(merged,C.W+'keepLines')
                private.append(merged)
            existing=styles.xpath('./w:style[@w:styleId=$sid]',namespaces=C.NS,sid=private_id)
            if existing:styles.remove(existing[0])
            styles.append(private);flattened.add(sid)
        if sid in flattened:style.set(C.W+'val','ZWC2025_'+sid)
        if direct is None:continue
        removed=False
        for name in ('firstLine','firstLineChars'):
            if C.W+name in direct.attrib:direct.attrib.pop(C.W+name);removed=True
        if removed:
            changed+=1
            if not direct.attrib:prop.remove(direct)
    if flattened:entries['word/styles.xml']=C.xml(styles)
    return changed

def link(source,output,color='0000FF',heading=None,end_heading=None,cjk_font='宋体',latin_font='Times New Roman'):
    root,entries=C.load_doc(source);before=C.text(root)
    original=[f['code'] for f in C.fields(root) if 'ZOTERO_' in f['code']]
    # Only remove our own links/bookmarks. Other hyperlinks remain untouched.
    for h in list(root.iter(C.W+'hyperlink')):
        if h.get(C.W+'anchor','').startswith('ZWC_'):
            parent=h.getparent();i=parent.index(h)
            for n in list(h):parent.insert(i,n);i+=1
            parent.remove(h)
    for f in C.fields(root):
        if re.search(r'HYPERLINK\s+.*\\l\s+"?ZWC_',f['code']):
            if f['begin'].tag==C.W+'fldSimple':
                n=f['begin'];p=n.getparent();i=p.index(n)
                for child in list(n):p.insert(i,child);i+=1
                p.remove(n)
            else:
                for n in f['controls']:n.getparent().remove(n)
    ids={n.get(C.W+'id') for n in root.iter(C.W+'bookmarkStart') if n.get(C.W+'name','').startswith('ZWC_')}
    for tag in ('bookmarkStart','bookmarkEnd'):
        for n in list(root.iter(C.W+tag)):
            if n.get(C.W+'id') in ids:n.getparent().remove(n)
    fs=[f for f in C.fields(root) if 'data' in f]
    if not fs:raise C.Blocked('No Zotero citation fields')
    items={i['uris'][0]:i for f in fs for i in f['data']['citationItems']}
    ps,start,end=C.boundaries(root,heading,end_heading);refs=ps[start+1:end];targets={};num_map={};refyears={}
    normalize_bibliography_indents(entries,refs)
    for uri,it in items.items():
        c=it['itemData'];d=C.doi(c.get('DOI',''));title=C.norm(c.get('title',''))
        hits=[p for p in refs if bibliography_match(c,C.text(p))]
        if len(hits)!=1:raise C.Blocked('Bibliography mapping needs review for '+c.get('title',''))
        p=hits[0];anchor='ZWC_'+hashlib.sha1(uri.encode()).hexdigest()[:16];targets[uri]=(p,anchor)
        s=C.text(p);m=re.match(r'^\s*(?:\[(\d+)\]|(\d+)\.)',s)
        if m:num_map[int(m.group(1) or m.group(2))]=uri
        refyears[uri]=set(C.YEAR.findall(s))
    maxid=max([int(n.get(C.W+'id')) for n in root.iter(C.W+'bookmarkStart') if n.get(C.W+'id','').isdigit()]+[0])
    for uri,(p,anchor) in targets.items():
        maxid+=1;a=E.Element(C.W+'bookmarkStart',{C.W+'id':str(maxid),C.W+'name':anchor});b=E.Element(C.W+'bookmarkEnd',{C.W+'id':str(maxid)})
        # A point bookmark inside the bibliography result avoids spanning its field controls.
        first=next((n for n in p if any(t.text for t in n.iter(C.W+'t'))),None)
        if first is None:raise C.Blocked('Empty target paragraph')
        at=p.index(first);p.insert(at,a);p.insert(at+1,b)
    linked=0;hidden=[]
    for f in fs:
        s=f['text'];its=f['data']['citationItems'];uris=[i['uris'][0] for i in its];spans=[]
        numeric=list(C.NUM.finditer(s))
        numeric_only=bool(numeric) and not re.sub(r'[\s,，;；]', '', C.NUM.sub('',s))
        if numeric_only:
            nums=list(dict.fromkeys(n for m in numeric for n in C.expand_numbers(m.group(1))))
            if {num_map.get(n) for n in nums}!=set(uris):raise C.Blocked('Numeric results do not match bibliography; run Zotero Refresh')
            shown=[]
            for cluster in numeric:
                values=C.expand_numbers(cluster.group(1))
                if len(values)==1:
                    n=values[0];shown.append(n);spans.append((cluster.start(),cluster.end(),targets[num_map[n]][1]))
                else:
                    for m in re.finditer(r'\d+',cluster.group()):
                        n=int(m.group());shown.append(n);spans.append((cluster.start()+m.start(),cluster.start()+m.end(),targets[num_map[n]][1]))
            hidden.extend(n for n in nums if n not in shown)
        elif len(uris)==1:spans=[(0,len(s),targets[uris[0]][1])]
        else:
            used=set()
            for m in C.YEAR.finditer(s):
                choices=[u for u in uris if m.group() in refyears[u] and u not in used]
                if len(choices)>1:
                    segment=re.split(r'[;；]',s[:m.start()])[-1]
                    choices=[u for u in choices if C.norm(C.family_year({'csl':items[u]['itemData']})[0]) in C.norm(segment)]
                if len(choices)!=1:raise C.Blocked('Ambiguous rendered author/year span: '+s)
                u=choices[0];used.add(u);spans.append((m.start(),m.end(),targets[u][1]))
            if used!=set(uris):raise C.Blocked('Not all cited works have visible author/year targets')
        pos=0
        for t in list(f['nodes']):
            value=t.text or '';a=pos;b=a+len(value);pos=b
            if not value:continue
            r=t.getparent()
            if r.tag!=C.W+'r' or len(r.findall(C.W+'t'))!=1 or any(n.tag not in (C.W+'t',C.W+'rPr',C.W+'lastRenderedPageBreak') for n in r):raise C.Blocked('Unsupported result run')
            parent=r.getparent()
            if parent.tag!=C.W+'p':raise C.Blocked('Existing non-owned citation hyperlink requires review')
            cuts=sorted({a,b}|{max(a,l) for l,h,k in spans if l<b and h>a}|{min(b,h) for l,h,k in spans if l<b and h>a})
            idx=parent.index(r)
            for l,h in zip(cuts,cuts[1:]):
                nr=copy.deepcopy(r);nr.find(C.W+'t').text=value[l-a:h-a];nr.find(C.W+'t').set(C.XML+'space','preserve')
                if l!=a:
                    for marker in list(nr.findall(C.W+'lastRenderedPageBreak')):nr.remove(marker)
                rp=nr.find(C.W+'rPr')
                if rp is None:rp=E.Element(C.W+'rPr');nr.insert(0,rp)
                for n in list(rp):
                    if n.tag in (C.W+'color',C.W+'u'):rp.remove(n)
                E.SubElement(rp,C.W+'color',{C.W+'val':color});E.SubElement(rp,C.W+'u',{C.W+'val':'none'})
                target=next((k for lo,hi,k in spans if lo<=l and h<=hi),None);node=nr
                if target:node=E.Element(C.W+'hyperlink',{C.W+'anchor':target,C.W+'history':'1'});node.append(nr);linked+=1
                parent.insert(idx,node);idx+=1
            parent.remove(r)
    final_fields=C.fields(root)
    font_nodes={n for f in final_fields if 'data' in f or 'ADDIN ZOTERO_BIBL' in f['code'] for n in f['nodes']}
    font_nodes.update(n for p,a in targets.values() for n in p.iter(C.W+'t'))
    formatted_runs=set_fonts(font_nodes,cjk_font,latin_font)
    if C.text(root)!=before:raise C.Blocked('Visible text changed')
    if [f['code'] for f in C.fields(root) if 'ZOTERO_' in f['code']]!=original:raise C.Blocked('Zotero codes changed')
    C.save_doc(output,root,entries,source)
    return {'link_elements':linked,'targets':len(targets),'collapsed_numbers_without_visible_glyph':sorted(set(hidden)),'text_and_zotero_codes_preserved':True,'fonts':{'eastAsia':cjk_font,'latin':latin_font,'formatted_runs':formatted_runs},'author_year_multi':'Years linked individually; narrative authors outside fields unchanged'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--output',required=True);p.add_argument('--heading');p.add_argument('--end-heading');p.add_argument('--color',default='0000FF');p.add_argument('--cjk-font',default='宋体');p.add_argument('--latin-font',default='Times New Roman');a=p.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        if not re.fullmatch('[0-9A-Fa-f]{6}',a.color):raise C.Blocked('Use a six-digit RGB color')
        print(json.dumps(link(a.source,a.output,a.color,a.heading,a.end_heading,a.cjk_font,a.latin_font),ensure_ascii=False,indent=2))
    except C.Blocked as e:p.exit(2,'BLOCKED: '+str(e)+'\n')
