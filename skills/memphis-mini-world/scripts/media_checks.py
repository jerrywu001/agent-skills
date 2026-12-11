#!/usr/bin/env python3
"""Small production helpers, not a claim that a movie was watched or heard."""
from __future__ import annotations
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path


def audio_sample_count(fmt, audio):
    count = fmt['durationSeconds'] * audio['sampleRate']
    if not math.isfinite(count) or abs(count-round(count)) > 1e-7:
        raise ValueError('duration must map to an integer PCM sample count')
    return round(count)


def frame_to_sample(frame, fps, sample_rate):
    if type(frame) is not int or frame < 0 or fps <= 0 or sample_rate <= 0:
        raise ValueError('invalid frame/audio clock')
    return int(math.floor(frame*sample_rate/fps + .5))


def loudnorm_json(stderr):
    # FFmpeg may print a progress/summary line after its JSON. Do not parse
    # the complete tail as one JSON document and then rerun costly work.
    for position in reversed([i for i,c in enumerate(stderr) if c=='{']):
        try:
            data,_ = json.JSONDecoder().raw_decode(stderr[position:])
            if isinstance(data,dict) and {'input_i','input_tp'}.issubset(data):
                if not all(math.isfinite(float(data[k])) for k in ['input_i','input_tp']):
                    raise ValueError('silent/nonfinite loudness measurement')
                return data
        except json.JSONDecodeError:
            continue
    raise ValueError('FFmpeg loudnorm measurement absent or invalid')


def validate_streams(probe, fmt, audio):
    videos=[s for s in probe['streams'] if s['codec_type']=='video']
    sounds=[s for s in probe['streams'] if s['codec_type']=='audio']
    if len(videos)!=1:
        raise ValueError('one video stream required')
    v=videos[0]
    if (v['width'],v['height'],v['codec_name'],v['pix_fmt']) != (fmt['width'],fmt['height'],'h264','yuv420p'):
        raise ValueError('wrong video format')
    if Fraction(v['avg_frame_rate']) != Fraction(fmt['fps']) or int(v['nb_frames'])!=fmt['frameCount']:
        raise ValueError('wrong video frame clock/count')
    if abs(float(v['duration'])-fmt['durationSeconds'])>1/fmt['fps'] or abs(float(v.get('start_time',0)))>1/fmt['fps']:
        raise ValueError('wrong video duration/start')
    if audio['enabled']:
        if len(sounds)!=1:
            raise ValueError('declared audio missing')
        a=sounds[0]
        if (a['codec_name'],int(a['sample_rate']),a['channels']) != ('aac',audio['sampleRate'],audio['channels']):
            raise ValueError('wrong audio format')
        # AAC padding is evaluated separately from source PCM length.
        if abs(float(a.get('start_time',0)))>1/fmt['fps'] or abs(float(a['duration'])-fmt['durationSeconds'])>max(.03,1024/audio['sampleRate']):
            raise ValueError('AAC timeline mismatch')
    elif sounds:
        raise ValueError('unexpected audio')
    return {'metadataPassed':True,'audioSamplesPerChannel':audio_sample_count(fmt,audio) if audio['enabled'] else 0,
            'continuousPlaybackWatched':False,'actualListeningPerformed':False}


def rgba_digest(png):
    from PIL import Image
    with Image.open(png) as image:
        rgba=image.convert('RGBA')
        if rgba.getchannel('A').getextrema()!=(255,255):
            raise ValueError('nonopaque source frame')
        return hashlib.sha256(rgba.tobytes()).hexdigest()


def compare_sample(source_png, uncompressed_yuv420_png, encoded_png):
    import numpy as np
    from PIL import Image
    def read(p):
        with Image.open(Path(p)) as im:return np.asarray(im.convert('RGB'),dtype=np.float64)
    source,baseline,encoded=map(read,[source_png,uncompressed_yuv420_png,encoded_png])
    if source.shape!=baseline.shape or source.shape!=encoded.shape:
        raise ValueError('comparison dimensions differ')
    def psnr(a,b):
        mse=float(np.mean((a-b)**2))
        return None if mse==0 else 10*math.log10(255**2/mse)
    return {'sourceRgbPsnrDb':psnr(source,encoded),'chromaBaselinePsnrDb':psnr(source,baseline),
            'codecPsnrDb':psnr(baseline,encoded),'identicalCodecPixels':bool(np.array_equal(baseline,encoded)),
            'comparison':'same BT.709/range/YUV420 conversion required; no universal artistic pass threshold'}
