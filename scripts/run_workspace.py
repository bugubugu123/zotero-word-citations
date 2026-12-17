"""Create a manuscript-adjacent run directory and editing copy; no Word writes."""
import argparse
import datetime
import json
import secrets
import shutil
import re
import os
import hashlib
from pathlib import Path
import citations as C


def reserve(parent, source, run_date):
    """Reserve a per-source increasing sequence across dates and removed run dirs."""
    identity=hashlib.sha256(os.path.normcase(str(source)).encode()).hexdigest()[:24]
    index=source.parent/'.zotero-run-index';index.mkdir(exist_ok=True)
    lock=index/(identity+'.lock');ledger=index/(identity+'.json')
    try:lock.mkdir()
    except FileExistsError:raise C.Blocked('Run sequence is locked; check the other initializer before retrying')
    try:
        state=C.read_json(ledger) if ledger.exists() else {'last_sequence':0}
        n=state['last_sequence']
        if not isinstance(n,int) or n<0:raise C.Blocked('Invalid run sequence index; inspect before retrying')
        pattern=re.compile(re.escape(source.stem)+r'_(\d{8})_(\d+)(?:_引用副本\.docx)?$')
        for folder in {parent,source.parent}:
            for path in folder.iterdir():
                match=pattern.fullmatch(path.name)
                if match:n=max(n,int(match.group(2)))
        while True:
            n+=1;name=f'{source.stem}_{run_date}_{n}';run=parent/name;working=parent/(name+'_引用副本.docx')
            if working.exists():continue
            try:run.mkdir();break
            except FileExistsError:continue
        pending=index/(identity+'.tmp-'+secrets.token_hex(4))
        C.dump(pending,{'source':str(source),'last_sequence':n,'last_date':run_date})
        pending.replace(ledger)
        return run,working,n
    finally:lock.rmdir()


def initialize(source, directory=None, audit_only=False, run_date=None):
    source = Path(source).resolve(strict=True)
    if source.suffix.lower() != '.docx':
        raise C.Blocked('A saved DOCX is required')
    C.load_doc(source)
    source_hash = C.digest(source)
    parent = Path(directory).resolve(strict=True) if directory else source.parent
    if not parent.is_dir():
        raise C.Blocked('Output directory does not exist')
    # An agent checks live/unsaved Word state before calling this disk-only helper.
    run_date=run_date or datetime.datetime.now().strftime('%Y%m%d')
    if not re.fullmatch(r'\d{8}',run_date):raise C.Blocked('Run date must be YYYYMMDD')
    datetime.datetime.strptime(run_date,'%Y%m%d')
    run,working,sequence=reserve(parent,source,run_date)
    snapshot = run / 'source.docx'
    paths = {'schema':1, 'status':'initializing', 'source':str(source),
             'source_sha256':source_hash, 'run_directory':str(run),'run_date':run_date,'sequence':sequence,
             'source_snapshot':str(snapshot), 'working_copy':None if audit_only else str(working),
             'audit_only':audit_only, 'created_at':datetime.datetime.now().astimezone().isoformat(),
             'candidate':str(run/'candidate.docx'), 'verified_output':str(run/'verified.docx'),
             'library':str(run/'library.json'), 'plan':str(run/'plan.json'),
             'native_report':str(run/'native.json'), 'report':str(run/'report.md')}
    try:
        with snapshot.open('xb') as dest, source.open('rb') as src:
            shutil.copyfileobj(src,dest)
        if not audit_only:
            with working.open('xb') as dest, snapshot.open('rb') as src:
                shutil.copyfileobj(src,dest)
        if C.digest(source)!=source_hash or C.digest(snapshot)!=source_hash or (not audit_only and C.digest(working)!=source_hash):
            raise C.Blocked('Source changed while copying; do not use this run')
        paths['status']='ready'
    except Exception as exc:
        paths.update(status='blocked',error=str(exc))
        raise
    finally:
        C.dump(run/'run.json',paths)
    return paths


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True)
    p.add_argument('--directory',help='Use only for an explicitly requested different output directory')
    p.add_argument('--audit-only',action='store_true')
    p.add_argument('--date',help='Current user-local run date YYYYMMDD when host timezone differs')
    a=p.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        print(json.dumps(initialize(a.source,a.directory,a.audit_only,a.date),ensure_ascii=False,indent=2))
    except (C.Blocked,OSError,ValueError) as exc:
        p.exit(2,'BLOCKED: '+str(exc)+'\n')


if __name__=='__main__':main()
