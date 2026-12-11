#!/usr/bin/env python3
"""Check actual video metadata and compare to a storyboard when supplied."""
import argparse, json, math, shutil, subprocess, sys
from fractions import Fraction
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('video',type=Path);p.add_argument('--storyboard',type=Path);args=p.parse_args()
    if not shutil.which('ffprobe'):p.error('ffprobe not found')
    r=subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(args.video)],capture_output=True,text=True)
    if r.returncode:print(r.stderr,file=sys.stderr);return 2
    try:
        d=json.loads(r.stdout);v=next(s for s in d['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic'));fps=float(Fraction(v['avg_frame_rate']));duration=float(v.get('duration') or d['format']['duration']);audio=any(s['codec_type']=='audio' for s in d['streams'])
        if fps<=0 or not math.isfinite(duration) or duration<=0:raise ValueError('invalid fps/duration')
        print(json.dumps({'width':v['width'],'height':v['height'],'fps':fps,'duration':duration,'codec':v['codec_name'],'pix_fmt':v.get('pix_fmt'),'audio':audio},indent=2))
        errors=[]
        if args.storyboard:
            expected=json.loads(args.storyboard.read_text(encoding='utf-8'))
            for key in ('width','height'):
                if v[key]!=expected[key]:errors.append(f'{key} mismatch: {v[key]} != {expected[key]}')
            if abs(fps-expected['fps'])>0.01:errors.append('fps mismatch')
            if abs(duration-expected['duration'])>max(0.05,1.1/expected['fps']):errors.append('duration mismatch')
            if expected.get('audio_required') and not audio:errors.append('required audio missing')
        for e in errors:print('FAIL:',e,file=sys.stderr)
        if not errors:print('PASS: metadata checks only; visual quality and A/V sync not verified.')
        return bool(errors)
    except (OSError,ValueError,KeyError,StopIteration,ZeroDivisionError,TypeError) as e:print(f'Probe failed: {e}',file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
