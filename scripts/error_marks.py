"""Apply reviewed red/yellow error marks without changing text or field codes."""
import argparse,copy,json
from pathlib import Path
from lxml import etree as E
import citations as C


def paint(run):
    props=run.find(C.W+'rPr')
    if props is None:props=E.Element(C.W+'rPr');run.insert(0,props)
    for tag,value in [('color','FF0000'),('highlight','yellow')]:
        for node in list(props.findall(C.W+tag)):props.remove(node)
        E.SubElement(props,C.W+tag,{C.W+'val':value})


def mark_span(p,start,end):
    spans=[];off=0
    for t in p.iter(C.W+'t'):
        value=t.text or '';a=off;off+=len(value)
        if a<end and off>start:
            run=t.getparent();full=start<=a and off<=end
            if run.tag!=C.W+'r' or len(run.findall(C.W+'t'))!=1 or (not full and any(x.tag not in (C.W+'rPr',C.W+'t',C.W+'lastRenderedPageBreak') for x in run)):
                raise C.Blocked('Complex run requires native range formatting')
            spans.append((t,run,a,value,full))
    if not spans:raise C.Blocked('No visible text at target')
    for t,run,a,value,full in reversed(spans):
        if full:paint(run);continue
        left=max(0,start-a);right=min(len(value),end-a);parent=run.getparent();at=parent.index(run)
        parts=[(value[:left],False),(value[left:right],True),(value[right:],False)];first=True
        for text,coloured in parts:
            if not text:continue
            clone=copy.deepcopy(run);clone.find(C.W+'t').text=text;clone.find(C.W+'t').set(C.XML+'space','preserve')
            if not first:
                for br in list(clone.findall(C.W+'lastRenderedPageBreak')):clone.remove(br)
            if coloured:paint(clone)
            parent.insert(at,clone);at+=1;first=False
        parent.remove(run)


def apply(plan,output,report):
    source=Path(plan['source']).resolve();output=Path(output).resolve();report=Path(report).resolve()
    if len({source,output,report})!=3 or output.exists() or report.exists():raise C.Blocked('Use fresh distinct output and receipt paths')
    if plan.get('schema')!=1 or plan.get('reviewed') is not True:raise C.Blocked('Reviewed error-mark plan required')
    if C.digest(source)!=plan['source_sha256']:raise C.Blocked('Error-mark plan source changed')
    root,entries=C.load_doc(source);ps=list(root.find(C.W+'body').iter(C.W+'p'))
    baseline=C.text(root);fields=[(f['code'],f['text']) for f in C.fields(root)]
    targets=plan.get('marks',[])
    for m in targets:
        if m.get('role') not in ('citation','reference') or not m.get('error_code') or not m.get('reason'):raise C.Blocked('Each mark needs role, error code and reason')
        p=ps[m['paragraph']];s=C.text(p);a,b=m['start'],m['end']
        if not 0<=a<b<=len(s) or s[a:b]!=m['text']:raise C.Blocked('Error-mark target changed')
    applied=[];unmarked=[]
    for m in sorted(targets,key=lambda x:(x['paragraph'],x['start']),reverse=True):
        p=ps[m['paragraph']]
        try:
            if p.xpath('.//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo',namespaces=C.NS):raise C.Blocked('Revision range requires native formatting')
            mark_span(p,m['start'],m['end']);applied.append(m)
        except C.Blocked as exc:unmarked.append({**m,'marking_error':str(exc)})
    assert C.text(root)==baseline and [(f['code'],f['text']) for f in C.fields(root)]==fields
    for m in applied:
        off=0
        for t in ps[m['paragraph']].iter(C.W+'t'):
            end=off+len(t.text or '')
            if off<m['end'] and end>m['start']:
                props=t.getparent().find(C.W+'rPr')
                assert props.find(C.W+'color').get(C.W+'val')=='FF0000' and props.find(C.W+'highlight').get(C.W+'val')=='yellow'
            off=end
    if C.digest(source)!=plan['source_sha256']:raise C.Blocked('Source changed during marking')
    C.save_doc(output,root,entries,source)
    receipt={'status':'marked_xml_verified' if not unmarked else 'partial_marks_need_native_repair','source':str(source),'source_sha256':plan['source_sha256'],
             'output':str(output),'output_sha256':C.digest(output),'applied':applied,'unmarked':unmarked,
             'text_and_field_codes_preserved':True,'renumbering_permitted':False,'native_visual_validation':'pending',
             'restore_policy':'Resume from the hash-checked unmarked snapshot, or rebase and restore only owned marks if the user edited the copy.'}
    C.dump(report,receipt);return receipt


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',required=True);p.add_argument('--output',required=True);p.add_argument('--report',required=True);a=p.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        r=apply(C.read_json(a.plan),a.output,a.report);print(json.dumps({k:r[k] for k in ('status','output','renumbering_permitted')},ensure_ascii=False))
        return 2 if r['unmarked'] else 0
    except (C.Blocked,OSError,ValueError,IndexError) as exc:p.exit(2,'BLOCKED: '+str(exc)+'\n')


if __name__=='__main__':raise SystemExit(main())
