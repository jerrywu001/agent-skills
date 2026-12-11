#!/usr/bin/env python3
"""Extract specified times from a rendered video and label a contact sheet. Requires ffmpeg and Pillow."""
import argparse, io, math, shutil, subprocess, sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path);p.add_argument('--times',required=True,help='comma-separated seconds');p.add_argument('--out',required=True,type=Path);p.add_argument('--cols',type=int,default=4);p.add_argument('--width',type=int,default=320);args=p.parse_args()
    if not shutil.which('ffmpeg'): p.error('ffmpeg not found')
    try: from PIL import Image, ImageDraw
    except ImportError: p.error('Pillow required: install in your chosen Python environment')
    try: times=[float(x) for x in args.times.split(',')]
    except ValueError: p.error('invalid --times')
    if not times or any(not math.isfinite(t) or t<0 for t in times) or not 1<=args.cols<=12 or not 80<=args.width<=1920: p.error('invalid times/cols/width')
    frames=[]
    for t in times:
        cmd=['ffmpeg','-v','error','-ss',str(t),'-i',str(args.video),'-frames:v','1','-vf',f'scale={args.width}:-2','-f','image2pipe','-vcodec','png','-']
        r=subprocess.run(cmd,capture_output=True)
        if r.returncode or not r.stdout: p.error(f'frame extraction failed at {t}s: {r.stderr.decode(errors="replace")}')
        frames.append(Image.open(io.BytesIO(r.stdout)).convert('RGB'))
    cols=min(args.cols,len(frames));rows=math.ceil(len(frames)/cols);height=max(im.height for im in frames);gap=8;label=24
    sheet=Image.new('RGB',(gap+cols*(args.width+gap),gap+rows*(height+label+gap)),(21,24,29));draw=ImageDraw.Draw(sheet)
    for i,(t,im) in enumerate(zip(times,frames)):
        x=gap+(i%cols)*(args.width+gap);y=gap+(i//cols)*(height+label+gap);sheet.paste(im,(x,y));draw.text((x+5,y+height+5),f'{t:.3f}s',fill=(240,240,240))
    args.out.parent.mkdir(parents=True,exist_ok=True);sheet.save(args.out);print(args.out)
if __name__=='__main__':main()
