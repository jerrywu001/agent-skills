import unittest,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import takes,check_masters

class PickupTests(unittest.TestCase):
    def test_spoken_hint_stays_local(self):
        text,meta,key=takes.spec({'text':'转一圈','spoken':'赚一圈'},'zh')
        self.assertEqual(text,'转一圈');self.assertEqual(meta['text'],'赚一圈')
        self.assertEqual(key,takes.spec('赚一圈','zh')[2])
        self.assertNotEqual(key,takes.spec('转一圈','zh')[2])
        self.assertNotEqual(key,takes.spec({'text':'赚一圈','seed':42},'zh')[2])

    def test_invalid_or_overlong(self):
        for bad in ['','你'*35,{'text':'你好','seed':True}]:
            with self.assertRaises(ValueError):takes.spec(bad,'zh')
        with self.assertRaises(ValueError):takes.spec('word '*22,'en')
        with self.assertRaises(ValueError):takes.inventory({'zh':[[]]*5},Path('.'))

    def test_changed_cache_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'a.wav';_,meta,_=takes.spec('a','en');p.write_bytes(b'old')
            p.with_suffix('.ming.json').write_text(json.dumps(dict(meta,sha256=takes.ming.digest(p))))
            self.assertTrue(takes.check_file(p,meta));p.write_bytes(b'new')
            with self.assertRaises(ValueError):takes.check_file(p,meta)

    def test_truncated_movie(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bad.mp4';path.write_bytes(b'\x00\x00\x00\x20moov')
            with self.assertRaises(ValueError):check_masters.verify(path,1920,1080,150)
