#!/usr/bin/env python3
"""Validate Skill planning data, not pdoom runtime behavior (standard library only)."""
import argparse, json, math, sys
from pathlib import Path

EPS = 1e-6
CAMERAS = set('static pan tilt dolly-in zoom-in dolly-out truck pedestal orbit tracking handheld whip-pan crane-up aerial tiny-planet orbit-360 bullet-time roll dolly-zoom rack-focus crash-zoom fpv dive bolt-cam custom'.split())
TYPE_ROLES = set('none screen path spatial glyph mixed'.split())

def numeric(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def words(x):
    return isinstance(x, str) and bool(x.strip())

def strings(x, empty=False):
    return isinstance(x,list) and (empty or bool(x)) and all(words(v) for v in x)

def close(a,b):
    return math.isclose(a,b,rel_tol=0,abs_tol=EPS)

def window(obj, lo, hi):
    a,b=obj.get('start'),obj.get('end')
    return numeric(a) and numeric(b) and lo-EPS <= a < b <= hi+EPS

def cover(entries,lo,hi,label,errors):
    """Validate sequential, contiguous windows. Return valid entries for further checking."""
    if not isinstance(entries,list) or not entries:
        errors.append(f'{label}: nonempty array required'); return []
    last=lo; good=[]
    for i,x in enumerate(entries):
        p=f'{label}[{i}]'
        if not isinstance(x,dict) or not window(x,lo,hi):
            errors.append(f'{p}: invalid time window');continue
        if not close(x['start'],last): errors.append(f'{p}: gap or overlap')
        last=x['end'];good.append((p,x))
    if not close(last,hi): errors.append(f'{label}: must end at {hi}')
    return good

def camera_id(x):
    return isinstance(x,str) and x in CAMERAS

def check_shots(s,p,errors):
    ids=set()
    for q,shot in cover(s.get('shots'),s['start'],s['end'],p+'.shots',errors):
        sid=shot.get('id')
        if not words(sid) or sid in ids: errors.append(f'{q}: missing/duplicate shot id')
        else: ids.add(sid)
        for k in ('purpose','visual','motion'):
            if not words(shot.get(k)):errors.append(f'{q}: missing {k}')
        cam=shot.get('camera')
        if not isinstance(cam,dict):errors.append(f'{q}: camera object required')
        else:
            if not camera_id(cam.get('primary')):errors.append(f'{q}: invalid primary camera technique')
            aux=cam.get('secondary')
            if not isinstance(aux,list) or not all(camera_id(a) for a in aux):errors.append(f'{q}: invalid secondary camera techniques')
            if cam.get('space') not in ('2d','3d','mixed'):errors.append(f'{q}: invalid camera space')
            for k in ('projection','path','target','fov','roll','focus','easing'):
                if not words(cam.get(k)):errors.append(f'{q}: missing camera.{k} (describe none if inapplicable)')
            if not strings(cam.get('constraints')):errors.append(f'{q}: camera constraints required')
        ty=shot.get('typography')
        if not isinstance(ty,dict) or not isinstance(ty.get('role'),str) or ty['role'] not in TYPE_ROLES or not words(ty.get('intent')):
            errors.append(f'{q}: typography role/intent required')
        elif ty['role']!='none' and not words(ty.get('text')):errors.append(f'{q}: typography text required (describe dynamic content if needed)')
        events=shot.get('events')
        if not isinstance(events,list):errors.append(f'{q}: events array required (may be empty)')
        else:
            for i,event in enumerate(events):
                e=f'{q}.events[{i}]'
                if not isinstance(event,dict):errors.append(f'{e}: object required');continue
                t,dt=event.get('at'),event.get('duration')
                if not numeric(t) or not numeric(dt) or dt<0 or not shot['start']-EPS<=t<shot['end'] or t+dt>shot['end']+EPS:
                    errors.append(f'{e}: at/duration outside shot window')
                if not words(event.get('trigger')) or not words(event.get('action')):errors.append(f'{e}: trigger/action required')
        if not strings(shot.get('source_refs')):errors.append(f'{q}: candidate source_refs required (not proof of reuse)')
        if not strings(shot.get('review')):errors.append(f'{q}: concrete review criteria required')

def check(d,allow_v2=False):
    errors=[]
    if not isinstance(d,dict):return ['root must be an object']
    version=d.get('schema_version',2)
    v3=version==3
    if not v3 and not (allow_v2 and version==2):errors.append('schema_version must be 3 (use --allow-v2 only for legacy structural review)')
    duration,fps=d.get('duration'),d.get('fps')
    if not numeric(duration) or duration<=0:errors.append('duration must be positive')
    if not numeric(fps) or fps<=0:errors.append('fps must be positive')
    for k in ('width','height'):
        v=d.get(k)
        if not isinstance(v,int) or isinstance(v,bool) or v<=0 or v%2:errors.append(f'{k} must be a positive even integer')
    scenes=d.get('scenes')
    if not isinstance(scenes,list) or not scenes:return errors+['scenes must be a nonempty array']
    if errors:return errors
    if not close(duration*fps,round(duration*fps)):errors.append('duration must align to frame grid')
    if v3:
        motif=d.get('motif_plan')
        if not isinstance(motif,dict) or motif.get('mode') not in ('shared','intentional-none') or not words(motif.get('reason')):
            errors.append('motif_plan: mode and reason required')
        elif motif['mode']=='shared' and (not words(motif.get('motif')) or not strings(motif.get('invariants'))):errors.append('motif_plan: shared motif and invariants required')
        for p,x in cover(d.get('energy_curve'),0,duration,'energy_curve',errors):
            if not numeric(x.get('level')) or not 0<=x['level']<=100:errors.append(f'{p}: level must be 0–100')
            if not words(x.get('purpose')):errors.append(f'{p}: purpose required')
    ids,prev_end,prev_start=set(),0,None
    for i,s in enumerate(scenes):
        p=f'scene[{i}]'
        if not isinstance(s,dict):errors.append(f'{p}: must be an object');continue
        sid=s.get('id')
        if not words(sid):errors.append(f'{p}: missing id')
        elif sid in ids:errors.append(f'{p}: duplicate id {sid}')
        else:ids.add(sid)
        for k in ('visual','motion','camera','technique','entry','exit'):
            if not words(s.get(k)):errors.append(f'{p}: missing {k}')
        if not window(s,0,duration):errors.append(f'{p}: invalid start/end');continue
        start,end=s['start'],s['end']
        if prev_start is not None and (start<=prev_start or end<=prev_end):errors.append(f'{p}: scene windows must progress in time')
        trans=s.get('transition_in')
        if not isinstance(trans,dict):errors.append(f'{p}: transition_in required');trans={}
        overlap=trans.get('duration',0)
        if not numeric(overlap) or overlap<0 or overlap>=end-start:errors.append(f'{p}: invalid transition duration');overlap=0
        if not close(start,prev_end-overlap):errors.append(f'{p}: gap or undeclared overlap')
        if i==0 and overlap!=0:errors.append(f'{p}: first scene cannot overlap previous scene')
        if i>1:
            earlier=scenes[i-2]
            if isinstance(earlier,dict) and numeric(earlier.get('end')) and start<earlier['end']-EPS:errors.append(f'{p}: triple overlap is not supported by this planning contract')
        if trans.get('type') not in ('cut',None) and not words(trans.get('anchor')):errors.append(f'{p}: non-cut transition requires an anchor')
        if not words(trans.get('type')):errors.append(f'{p}: missing transition type')
        if trans.get('type') in ('cut','match-cut') and overlap!=0:errors.append(f'{p}: cuts cannot overlap')
        times=s.get('review_times')
        if not isinstance(times,list) or not times:errors.append(f'{p}: missing review_times')
        elif any(not numeric(t) or not start<=t<end for t in times):errors.append(f'{p}: review times must lie in [start,end)')
        if v3:
            if not words(s.get('motif_state')):errors.append(f'{p}: motif_state required (may describe intentional absence)')
            h=trans.get('handoff')
            if not isinstance(h,dict) or not all(words(h.get(k)) for k in ('outgoing','incoming','intent')) or not strings(h.get('invariants'),empty=True):errors.append(f'{p}: transition handoff requires outgoing/incoming/intent/invariants')
            elif trans.get('type')=='match-cut' and not h['invariants']:errors.append(f'{p}: match-cut requires a shared invariant')
            check_shots(s,p,errors)
        prev_start,prev_end=start,end
    if not close(prev_end,duration):errors.append('last scene must end at duration')
    return errors

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('storyboard',type=Path);p.add_argument('--allow-v2',action='store_true');args=p.parse_args()
    try: data=json.loads(args.storyboard.read_text(encoding='utf-8'));errors=check(data,args.allow_v2)
    except (OSError,ValueError) as e:print(e,file=sys.stderr);return 2
    if errors:
        for e in errors:print('FAIL:',e,file=sys.stderr)
        return 1
    shots=sum(len(s.get('shots',[])) for s in data['scenes']) if data.get('schema_version')==3 else 0
    print(f"PASS (planning structure only): {len(data['scenes'])} scenes, {shots} V3 shots, {data['duration']}s, {data['width']}x{data['height']} @ {data['fps']}fps")
    return 0
if __name__=='__main__':sys.exit(main())
