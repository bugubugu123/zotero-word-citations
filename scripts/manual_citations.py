"""Explicit author-year migration retaining a manually maintained bibliography.

Supports reviewed partial conversion of static main-body citations, not numeric
hybrid numbering or repair of existing native citation fields.
"""
import argparse, hashlib, json, re, secrets
import citations as C


def sync_year_suffixes(source, output, heading=None, end_heading=None):
    """Sync only CSL disambiguation suffixes in a preserved manual reference list."""
    root,entries=C.load_doc(source);fs=C.fields(root)
    if any('ADDIN ZOTERO_BIBL' in f['code'] for f in fs):
        raise C.Blocked('Suffix sync is only for a manually maintained bibliography')
    ps,start,end=C.boundaries(root,heading,end_heading)
    suffixes={};items={}
    for f in fs:
        if 'data' not in f or len(f['data']['citationItems'])!=1:continue
        item=f['data']['citationItems'][0];uri=item['uris'][0]
        years=[m.group() for m in C.YEAR.finditer(f['text']) if m.group()[-1:].isalpha()]
        if not years:continue
        if len(set(years))!=1:raise C.Blocked('Ambiguous displayed year suffix')
        year=years[0]
        if uri in suffixes and suffixes[uri]!=year:raise C.Blocked('Inconsistent repeated year suffix')
        suffixes[uri]=year;items[uri]=item
    changes=[]
    for uri,year in suffixes.items():
        item=items[uri]['itemData'];title=C.norm(item.get('title',''));doi=C.doi(item.get('DOI',''))
        hits=[p for p in ps[start+1:end] if (doi and C.doi(C.text(p))==doi) or (len(title)>12 and title in C.norm(C.text(p)))]
        if len(hits)!=1:raise C.Blocked('Cannot uniquely map manual reference for year suffix')
        p=hits[0];match=C.YEAR.search(C.text(p))
        if match is None or match.group()[:4]!=year[:4]:raise C.Blocked('Year suffix sync cannot change a publication year')
        if match.group()==year:continue
        changes.append({'uri':uri,'paragraph':ps.index(p),'old':match.group(),'new':year})
        C.replace_span(p,match.start(),match.end(),match.group(),lambda rp:[C.make_run(year,rp)])
    C.save_doc(output,root,entries,source)
    return {'year_suffix_updates':changes,'reference_records_retained':sum(bool(C.text(p).strip()) for p in ps[start+1:end])}


def apply_manual(plan, library, output, style, locale='en-US'):
    if plan['config'].get('input_mode') != 'author-year':
        raise C.Blocked('Manual bibliography migration requires explicit author-year input mode')
    if not plan['config'].get('preserve_manual_bibliography'):
        raise C.Blocked('The reviewed plan must explicitly preserve the manual bibliography')
    if plan['existing']:
        raise C.Blocked('Existing native citations require native repair, not this static migration')
    if C.digest(plan['source']) != plan['sha256']:
        raise C.Blocked('Source changed since plan')
    if hashlib.sha256(json.dumps(library,sort_keys=True).encode()).hexdigest() != plan['library_sha256']:
        raise C.Blocked('Library snapshot changed since plan')
    unresolved = [o for o in plan['occurrences'] if o['status'] not in ('resolved','excluded')]
    if unresolved:
        raise C.Blocked('Resolve or explicitly defer each citation before partial migration')
    root, entries = C.load_doc(plan['source'])
    if root.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo',namespaces=C.NS):
        raise C.Blocked('Accept/reject revisions only through a separately authorized preparation')
    for name in plan['other_parts']:
        if not name.endswith('.xml'):continue
        part=C.E.fromstring(entries[name]);value=C.text(part)
        if 'ZOTERO_' in entries[name].decode('utf-8') or C.NUM.search(value) or any(C.YEAR.search(m.group()) for m in C.AUTHOR.finditer(value)):
            raise C.Blocked('Possible citations in another Word story require review: '+name)
    ps,start,end=C.boundaries(root,plan['config'].get('heading'),plan['config'].get('end_heading'))
    original_refs=[C.text(p) for p in ps[start+1:end]]
    old_fields=C.fields(root)
    bibliography=[f for f in old_fields if 'ADDIN ZOTERO_BIBL' in f['code']]
    if bibliography and not plan['config'].get('freeze_existing_bibliography'):
        raise C.Blocked('Explicitly authorize retaining an existing bibliography field as manual text')
    for f in bibliography:
        if any(next((p for p in n.iterancestors() if p.tag==C.W+'p'),None) not in ps[start+1:end] for n in f['nodes']):
            raise C.Blocked('Existing bibliography crosses the reviewed reference boundary')
        if f['begin'].tag==C.W+'fldSimple':
            n=f['begin'];parent=n.getparent();at=parent.index(n)
            for child in list(n):parent.insert(at,child);at+=1
            parent.remove(n)
        else:
            for n in f['controls']:n.getparent().remove(n)
    bykey={x['key']:x for x in library['items']}
    selected=[o for o in plan['occurrences'] if o['status']=='resolved']
    if not selected:raise C.Blocked('No resolved citations')
    for o in sorted(selected,key=lambda x:(x['paragraph'],x['start']),reverse=True):
        if o['kind']!='author-year':raise C.Blocked('Numeric citations cannot share a manual numbering sequence')
        items=[]
        for key in o['keys']:
            item=bykey[key];uri=item['uri']
            if not re.fullmatch(r'https?://zotero.org/(users/(?:local/)?[^/]+|groups/\d+)/items/[A-Z0-9]+',uri):
                raise C.Blocked('Missing canonical Zotero item URI')
            entry={'id':key,'uris':[uri],'itemData':item['csl']}
            if o['suppress_author']:entry['suppress-author']=True
            items.append(entry)
        data={'citationID':secrets.token_hex(5),'properties':{'formattedCitation':o['text'],
              'plainCitation':o['text'],'noteIndex':0},'citationItems':items,'schema':C.SCHEMA}
        code='ADDIN ZOTERO_ITEM CSL_CITATION '+json.dumps(data,ensure_ascii=False,separators=(',',':'))
        C.replace_span(ps[o['paragraph']],o['start'],o['end'],o['text'],lambda rp:C.make_field(code,o['text'],rp))
    if original_refs != [C.text(p) for p in ps[start+1:end]]:
        raise C.Blocked('Manual bibliography text changed')
    C.set_style(entries,style,locale)
    C.save_doc(output,root,entries,plan['source'])
    return {'converted_citation_fields':len(selected),'deferred_citation_groups':len(plan['occurrences'])-len(selected),
            'manual_reference_paragraphs':sum(bool(s.strip()) for s in original_refs),
            'frozen_bibliography_fields':len(bibliography),'requires':'Native refresh with --manual-bibliography'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('plan','library','output','style'):p.add_argument('--'+name,required=True)
    p.add_argument('--locale',default='en-US');a=p.parse_args()
    from check_update import require_supported
    require_supported()
    try:print(json.dumps(apply_manual(C.read_json(a.plan),C.read_json(a.library),a.output,a.style,a.locale),ensure_ascii=False,indent=2))
    except (C.Blocked,OSError,ValueError) as e:p.exit(2,'BLOCKED: '+str(e)+'\n')
