"""Local Lingguang pickups. Use one complete thought per row; no forced alignment or retiming."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import ming

LANGS = {'zh':'Chinese','en':'English'}

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def save(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def spec(item, lang):
    row = {'text':item} if isinstance(item,str) else item
    text = row['text'].strip()
    speech = row.get('spoken',text).strip()
    seed = row.get('seed',1895)
    if not text or not speech or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError('invalid text, pronunciation or seed')
    if len(re.findall(r'[\u3400-\u9fff]|[A-Za-z]+(?:[’\x27][A-Za-z]+)*',speech)) > (34 if lang=='zh' else 21):
        raise ValueError('split at a complete thought: '+text)
    take = dict(text=speech,lang=lang,seed=seed,voice='lingguang',model=ming.SNAPSHOT)
    key = hashlib.sha256(json.dumps(take,sort_keys=True).encode()).hexdigest()[:24]
    return text,take,key

def inventory(data, cache):
    rows={}
    for lang in LANGS:
        groups=data[lang]
        if len(groups)!=5 or any(not isinstance(g,list) or not g for g in groups):
            raise ValueError('expected five non-empty lists for '+lang)
        rows[lang]=[]
        for group in groups:
            parts=[]
            for item in group:
                text,take,key=spec(item,lang)
                parts.append((text,take,cache/(key+'.wav')))
            rows[lang].append(parts)
    return rows

def check_file(path,take):
    meta=path.with_suffix('.ming.json')
    if not path.exists() and not meta.exists():return False
    if not path.is_file() or not meta.is_file() or load(meta)!=dict(take,sha256=ming.digest(path)):
        raise ValueError('invalid cache; keep originals and use a new directory: '+str(path))
    return True

def record(rows,cache):
    jobs={}
    for groups in rows.values():
        for group in groups:
            for _,take,path in group:
                if not check_file(path,take):jobs[str(path.resolve())]=take
    print(f'{len(jobs)} new takes',flush=True)
    if not jobs:return
    ming.check();cache.mkdir(parents=True,exist_ok=True)
    data=[str(ming.HOME),str(ming.WEIGHTS),str(ming.VOICE),ming.PROMPT,list(jobs.items())]
    subprocess.run([ming.PY,'-I','-B',str(Path(ming.__file__).resolve()),'_speak'],input=json.dumps(data).encode(),env=ming.OFFLINE,cwd=ming.HOME,check=True)

def inspect(x,sr):
    import numpy as np
    if x.ndim!=1 or sr!=44100 or len(x)<sr*.25 or not np.isfinite(x).all():raise ValueError('invalid mono 44.1 kHz take')
    peak=float(np.max(abs(x)))
    if peak<.005 or peak>=.9999:raise ValueError('silent or full scale: re-record')
    # Inspect the joins separately. Never correct a bad synthesis by clipping or raising pitch.
    rms=np.sqrt(np.mean(x[:len(x)//441*441].reshape(-1,441)**2,axis=1))
    voiced=np.flatnonzero(rms>.001)
    if not voiced.size:raise ValueError('no speech detected')
    left=int(voiced[0]);right=int(len(rms)-voiced[-1]-1)
    crest=20*np.log10(peak/np.sqrt(np.mean(x*x)))
    warnings=[]
    if min(left,right)<7:warnings.append('short edge')
    if peak>.55 or crest>23:warnings.append('peak / roughness')
    if np.max(np.diff(voiced),initial=0)>90:warnings.append('internal pause')
    return left,right,warnings

def assemble(rows,dest):
    import numpy as np
    import soundfile as sf
    if dest.exists():raise ValueError('choose a new output directory')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work=Path(tmp)/'output';work.mkdir()
        script={'scripts':{},'assembly':{},'tts':'ming','paragraphs':True,
                'voices':{k:['Lingguang','Ming 3.0 TTS 0.5b'] for k in LANGS}}
        offsets={}
        for lang,groups in rows.items():
            script['scripts'][lang]=[];offsets[lang]=[];chapters=[]
            for ch,group in enumerate(groups,1):
                pieces=[];provenance=[];cues=[];pos=0;last=0
                name=f'{lang}-part-{ch:02}'
                for j,(text,take,path) in enumerate(group):
                    if not check_file(path,take):raise ValueError('missing '+str(path))
                    x,sr=sf.read(path);left,right,warn=inspect(x,sr)
                    if warn:print('REVIEW',name,j+1,', '.join(warn),text)
                    a=max(0,left-18)*441 if j else 0
                    b=len(x)-(max(0,right-18)*441 if j+1<len(group) else 0)
                    if np.max(abs(x[:a]),initial=0)>.012 or np.max(abs(x[b:]),initial=0)>.012:
                        raise ValueError('non-silent edit: '+text)
                    if j:
                        head=min(18,left);tail=min(18,last)
                        if head+tail<22:raise ValueError('insufficient room at join: '+text)
                        center=round(pos/sr+(head-tail)/200,3)
                        cues.append([round(center-.11,3),round(center+.11,3),.22])
                    last=right;pieces.append(x[a:b]);pos+=b-a
                    provenance.append(dict(source=path.name,sha256=ming.digest(path),startSample=a,endSample=b,**take))
                lines=[item[0] for item in group];script['scripts'][lang].append(lines)
                y=np.concatenate(pieces);dst=work/(name+'.wav');sf.write(dst,y,44100,subtype='FLOAT');digest=ming.digest(dst)
                script['assembly'][name]={'sha256':digest,'sources':provenance}
                # Cache identifier refers to the full chapter; per-pickup seeds live in assembly.
                save(dst.with_suffix('.ming.json'),dict(lang=lang,voice='lingguang',model=ming.SNAPSHOT,seed=1895,text=('' if lang=='zh' else ' ').join(lines),sha256=digest))
                offsets[lang].append(dict(continuous=True,duration=len(y)/44100,cues=cues))
                chapters.append(y)
            dry=np.concatenate(chapters);ends=np.concatenate([chapters[0],np.zeros(22050),chapters[-1]])
            for label,audio in [('dry',dry),('ends',ends)]:sf.write(work/f'{lang}-{label}.wav',audio,44100,subtype='PCM_24')
            print(lang, [round(len(a)/44100,3) for a in chapters],round(len(dry)/44100,3),'s')
        save(work/'script.json',script);save(work/'offsets.json',offsets)
        if dest.exists():raise ValueError('destination changed')
        work.rename(dest)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['plan','record','assemble']);p.add_argument('input',type=Path);p.add_argument('--cache',required=True,type=Path);p.add_argument('--out',type=Path)
    args=p.parse_args();rows=inventory(load(args.input),args.cache)
    if args.action=='plan':
        for lang,groups in rows.items():
            for i,g in enumerate(groups,1):
                for j,(text,take,path) in enumerate(g,1):
                    print(lang,i,j,path.name,'reuse' if check_file(path,take) else 'new',text)
    elif args.action=='record':record(rows,args.cache)
    else:
        if not args.out:p.error('assemble requires --out')
        assemble(rows,args.out)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError,ImportError) as error:sys.exit(str(error))
