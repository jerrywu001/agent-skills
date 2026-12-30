"""Local fixtures only. No model, audio libraries, TTS or network required."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


def fixture(root, fmt, duration):
    folder = root / 'episodes/example'
    media = root / 'public/media/example' / fmt
    index = root / 'src/lib/editions'
    for path in (folder, media, index):
        path.mkdir(parents=True, exist_ok=True)
    starts = [0, 10, 22, 34, 50]
    plan = dict(format=fmt, lengthSeconds=duration,
                scenes=[dict(id=str(i), start=at) for i, at in enumerate(starts)],
                scripts={lang: [[f'{fmt} {lang} {i}'] for i in range(5)] for lang in ('zh','en')},
                events={'outro': duration-1}, motion=[[0,0],[duration,60]],
                shots=[[0,0,0,0,10,0,0],[duration,0,0,0,12,0,0]])
    (folder/f'{fmt}.json').write_text(json.dumps(plan))
    revision = hashlib.sha256(json.dumps(plan,sort_keys=True).encode())
    cues, ends = {}, {}
    for lang in ('zh','en'):
        cues[lang] = [[at] for at in starts]
        ends[lang] = [at+1 for at in starts]
        text = '\n\n'.join(f'{i+1}\n00:00:{at:02},000 --> 00:00:{at+1:02},000\n{fmt} {lang} {i}'
                           for i, at in enumerate(starts))
        for ext, payload in [('srt',text.encode()), ('mp3',b'fixture only')]:
            (media/f'{lang}.{ext}').write_bytes(payload)
            revision.update(payload)
    path = index/f'example-{fmt}.json'
    path.write_text(json.dumps(dict(plan,cues=cues,ends=ends,revision=revision.hexdigest()[:16])))
    return path


class EditionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def cli(self, name, *args):
        return subprocess.run([sys.executable,'-B',SCRIPTS/name,*args], cwd=self.root,
                              env=dict(os.environ,MING_TTS_HOME=str(self.root/'Missing Model')),
                              capture_output=True, text=True, timeout=10)

    def test_verified_pair_and_stale_track(self):
        fixture(self.root,'portrait',75)
        fixture(self.root,'landscape',150)
        result = self.cli('check_series.py','example','--format','both')
        self.assertEqual(result.returncode,0,result.stderr)
        (self.root/'public/media/example/portrait/en.mp3').write_bytes(b'other version')
        self.assertNotEqual(self.cli('check_series.py','example','--format','both').returncode,0)

    def test_flexible_cut_and_missing_pair(self):
        fixture(self.root,'portrait',79)
        self.assertEqual(self.cli('check_series.py','example','--format','portrait').returncode,0)
        self.assertNotEqual(self.cli('check_series.py','example','--format','both').returncode,0)

    def test_branded_extension_keeps_body_and_checks_srt(self):
        path = fixture(self.root,'portrait',75)
        data = json.loads(path.read_text())
        data['lengthSeconds'] = 78
        data['shots'].append([78,0,0,0,13,0,0])
        data['motion'].append([78,62])
        data['closing'] = {l:[dict(start=74.5,end=77,text='Brand',word='Brand')] for l in ('zh','en')}
        media = self.root/'public/media/example/portrait'
        for l in ('zh','en'):
            p = media/f'{l}.srt'
            p.write_text(p.read_text()+'\n\n6\n00:01:14,500 --> 00:01:17,000\nBrand\n')
        def check():
            effective = {k:v for k,v in data.items() if k not in ('revision','ends','cues')}
            rev = hashlib.sha256(json.dumps(effective,sort_keys=True).encode())
            for l in ('zh','en'):
                for ext in ('srt','mp3'):
                    rev.update((media/f'{l}.{ext}').read_bytes())
            path.write_text(json.dumps(dict(data,revision=rev.hexdigest()[:16])))
            return self.cli('check_series.py','example','--format','portrait').returncode
        self.assertEqual(check(),0)
        data['closing']['zh'][0]['text'] = 'Brand changed'
        self.assertNotEqual(check(),0)
        data['closing']['zh'][0]['text'] = 'Brand'
        data['motion'][1][1] = 45
        self.assertNotEqual(check(),0)

    def test_offline_check_and_consent(self):
        result = self.cli('ming.py','check')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('model.safetensors',result.stderr)
        self.assertNotEqual(self.cli('ming.py','install').returncode,0)
        self.assertFalse((self.root/'Missing Model').exists())
