"""Read-only structural check for a flat MP4 from Coglogue's WebCodecs exporter. No decoding."""
from pathlib import Path
import argparse,struct,json,sys

def boxes(f,start,end):
    while start<end:
        if end-start<8:raise ValueError('truncated atom')
        f.seek(start);size,tag=struct.unpack('>I4s',f.read(8));header=8
        if size==1:
            size=struct.unpack('>Q',f.read(8))[0];header=16
        if not size:size=end-start
        if size<header or size>end-start:raise ValueError('invalid atom length')
        yield tag,(start+header,start+size)
        start+=size

def field(f,span,offset,code='I'):
    size=struct.calcsize('>'+code)
    if offset<0 or span[0]+offset+size>span[1]:raise ValueError('field outside atom')
    f.seek(span[0]+offset);return struct.unpack('>'+code,f.read(size))[0]

def verify(path,width,height,seconds,fps=60):
    with path.open('rb') as f:
        def children(box,tag):return [s for t,s in boxes(f,*box) if t==tag]
        def child(box,tag):
            found=children(box,tag)
            if len(found)!=1:raise ValueError(f'expected one {tag!r}')
            return found[0]
        root=(0,path.stat().st_size);media=child(root,b'mdat')
        if media[1]-media[0]<1024:raise ValueError('empty media')
        tracks=children(child(root,b'moov'),b'trak');seen=[]
        for tr in tracks:
            md=child(tr,b'mdia');h=child(md,b'mdhd');st=child(child(md,b'minf'),b'stbl')
            desc=child(st,b'stsd');codec=field(f,desc,12,'4s');seen.append(codec)
            v=field(f,h,0,'B');clock=field(f,h,20 if v else 12);duration=field(f,h,24 if v else 16,'Q' if v else 'I')
            if not clock or abs(duration/clock-seconds)>.12:raise ValueError('wrong duration')
            if codec==b'avc1':
                if (field(f,desc,40,'H'),field(f,desc,42,'H'))!=(width,height):raise ValueError('wrong dimensions')
                n=field(f,child(st,b'stsz'),8);timing=child(st,b'stts');count=field(f,timing,4)
                if count>(timing[1]-timing[0]-8)//8:raise ValueError('invalid stts')
                total=0
                for i in range(count):
                    total+=field(f,timing,8+i*8)
                    if field(f,timing,12+i*8)*fps!=clock:raise ValueError('wrong frame duration')
                if n!=seconds*fps or n!=total:raise ValueError('wrong number of frames')
            elif codec==b'mp4a':
                if field(f,desc,32,'H')!=2 or clock!=48000:raise ValueError('expected 48 kHz stereo')
        if sorted(seen)!=[b'avc1',b'mp4a']:raise ValueError('expected one H.264 and one AAC track')
        return n

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('slug');p.add_argument('folder',type=Path);args=p.parse_args()
    if not args.slug.isalnum():p.error('expected an episode slug')
    try:
        for fmt,ratio,w,h in [('portrait','9x16',1080,1920),('landscape','16x9',1920,1080)]:
            seconds=json.loads(Path(f'src/lib/editions/{args.slug}-{fmt}.json').read_text())['lengthSeconds']
            for lang in ['zh','en']:
                path=args.folder/f'{args.slug}-{lang}-{ratio}-60fps.mp4'
                n=verify(path,w,h,seconds);print(path.name,w,h,n,'frames, 60 fps, AAC stereo 48000')
    except (OSError,ValueError,KeyError,struct.error) as e:sys.exit(str(e))
