#!/usr/bin/env python3
"""Compare reference vs creative project's engine files; does NOT prove runtime reuse."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
from ensure_pdoom import file_hash, resolved


def compare(reference, project, revision=None):
    if reference == project or reference in project.parents or project in reference.parents:
        raise ValueError('Reference and project must be separate directories.')
    if not (reference/'app/src/engine/scene.ts').is_file():
        raise ValueError('Reference engine not found.')
    if not project.is_dir():
        raise ValueError('Project not found.')
    entries = []
    if revision:
        names = subprocess.check_output(['git','-C',str(reference),'ls-tree','-r','--name-only','-z',revision,'--','app/src/engine'])
        rels = [n.decode('utf-8') for n in names.split(b'\0') if n]
    else:
        rels = [p.relative_to(reference).as_posix() for p in sorted((reference/'app/src/engine').rglob('*')) if p.is_file()]
    if not rels:
        raise ValueError('No reference engine files at selected revision.')
    for rel in rels:
        dest = project/rel
        if revision:
            b = subprocess.check_output(['git','-C',str(reference),'show',f'{revision}:{rel}'])
            rh = hashlib.sha256(b).hexdigest()
        else:
            rh = file_hash(reference/rel)
        ph = file_hash(dest) if dest.is_file() else None
        entries.append({'file':rel, 'status':'missing' if ph is None else 'identical' if ph == rh else 'modified',
                        'reference_sha256':rh,'project_sha256':ph})
    counts = {s:sum(e['status']==s for e in entries) for s in ('identical','modified','missing')}
    return {'reference':str(reference),'project':str(project),'revision':revision,
            'counts':counts,'files':entries,'limitation':'File comparison only; verify actual imports, runtime calls, render tests and source log.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',required=True);p.add_argument('--project',required=True)
    p.add_argument('--revision',help='Recorded Git revision for baseline comparison (clean reference recommended)')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    try:
        r=compare(resolved(a.reference),resolved(a.project),a.revision)
        s=json.dumps(r,indent=2,ensure_ascii=False)
        if a.out:
            dest=resolved(a.out)
            ref=resolved(a.reference)
            if dest==ref or ref in dest.parents: raise ValueError('Do not modify reference')
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(s+'\n',encoding='utf-8')
        print(s)
        return 1 if r['counts']['missing'] else 0
    except Exception as e:
        print(f'Comparison failed: {e}',file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
