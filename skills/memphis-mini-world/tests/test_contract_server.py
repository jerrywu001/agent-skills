from __future__ import annotations
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from PIL import Image

SKILL=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SKILL/'scripts'))
import project_contract as contract
import export_server as server
import media_checks as media

CHECKS={key:True for key in ['repeat','outOfOrder','opaque','blankFirst','blankLast','startsAtZero','openingFromCenter','styleCalibrationReviewed','freshReload','motionSafety']}


def fixture(root):
    cfg=json.loads((SKILL/'assets/scene-template.json').read_text())
    cfg.update(scene='Synthetic protocol fixture, not an approved artwork',seed=42)
    cfg['format']={'width':8,'height':8,'fps':10,'durationSeconds':2,'frameCount':20}
    cfg['camera']['projection']='oblique-isometric'
    cfg['window'].update(x=1,y=1,width=6,height=5,introEndFrame=2,outroStartFrame=17)
    cfg['preview'].update(frames=[1,5,10,18],posterFrame=0,playbackStartFrame=0)
    (root/'scene.json').write_text(json.dumps(cfg))
    (root/'index.html').write_text('<canvas id="scene"></canvas><script src="scene.js"></script><script src="preview.js"></script>')
    (root/'scene.js').write_text('// renderer fixture')
    (root/'preview.js').write_text('// preview fixture')
    (root/'assets').mkdir();(root/'assets/frozen.bin').write_bytes(b'frozen')
    return cfg


def permission(state):
    return {'status':'approved','previewRevision':state['visualRevision'],'audioPlanRevision':state['audioPlanRevision'],
            'sampleFrames':state['preview']['frames'],'samplePixelHashes':{str(i):'a'*64 for i in state['preview']['frames']},
            'checks':dict(CHECKS),'acceptedElements':[],
            'fullApproval':{'visualRevision':state['visualRevision'],'audioPlanRevision':state['audioPlanRevision'],'userMessage':'SYNTHETIC TEST ONLY','at':'2026-01-01T00:00:00Z'}}


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.cfg=fixture(self.root)
    def tearDown(self):self.tmp.cleanup()
    def write(self): (self.root/'scene.json').write_text(json.dumps(self.cfg))

    def test_layered_versions(self):
        a=contract.revisions(self.root)
        self.cfg['audio']['bpm']=90;self.write();b=contract.revisions(self.root)
        self.assertEqual(a['visualRevision'],b['visualRevision']);self.assertNotEqual(a['audioPlanRevision'],b['audioPlanRevision'])
        (self.root/'soundtrack.py').write_text('# post-approval producer')
        self.cfg['production']['sources']=['soundtrack.py'];self.write();c=contract.revisions(self.root)
        self.assertEqual(b['visualRevision'],c['visualRevision']);self.assertEqual(b['audioPlanRevision'],c['audioPlanRevision']);self.assertNotEqual(b['productionRevision'],c['productionRevision'])
        (self.root/'review.json').write_text('{"acceptedElements":["car"]}')
        self.assertEqual(c,contract.revisions(self.root))
        (self.root/'scene.js').write_text('// changed drawing');self.assertNotEqual(c['visualRevision'],contract.revisions(self.root)['visualRevision'])

    def test_event_sound_and_timing_boundaries(self):
        self.cfg['events']=[{'id':'a','startFrame':1,'contactFrame':5,'endFrame':10,'sound':{'kind':'tap','gainDb':-20}}];self.write();a=contract.revisions(self.root)
        self.cfg['events'][0]['sound']['gainDb']=-18;self.write();b=contract.revisions(self.root)
        self.assertEqual(a['visualRevision'],b['visualRevision']);self.assertNotEqual(a['audioPlanRevision'],b['audioPlanRevision'])
        self.cfg['events'][0]['contactFrame']=6;self.write();c=contract.revisions(self.root)
        self.assertNotEqual(b['visualRevision'],c['visualRevision']);self.assertNotEqual(b['audioPlanRevision'],c['audioPlanRevision'])

    def test_partial_stale_or_unchecked_is_not_approval(self):
        state=contract.revisions(self.root);r=permission(state);self.assertTrue(contract.approved(r,state))
        for key,value in [('fullApproval',None),('status','awaiting_approval'),('previewRevision','b'*64),('samplePixelHashes',{}),('fullApproval','bad')]:
            candidate=copy.deepcopy(r);candidate[key]=value;candidate['acceptedElements']=['vehicles'];self.assertFalse(contract.approved(candidate,state))
        for key in CHECKS:
            if key=='motionSafety':continue
            candidate=copy.deepcopy(r);candidate['checks'][key]=False;self.assertFalse(contract.approved(candidate,state))
        state['safetyRequired']=True;candidate=copy.deepcopy(r);candidate['checks']['motionSafety']=False;self.assertFalse(contract.approved(candidate,state))

    def test_nondefault_format_and_sample_clock(self):
        self.cfg['format']={'width':640,'height':360,'fps':30,'durationSeconds':8,'frameCount':240}
        self.cfg['window'].update(introEndFrame=40,outroStartFrame=215)
        self.cfg['preview']['frames']=[12,70,150,230];self.write()
        self.assertEqual(contract.revisions(self.root)['format']['frameCount'],240)
        self.assertEqual(media.audio_sample_count(self.cfg['format'],{'sampleRate':44100}),352800)
        self.assertEqual(media.frame_to_sample(15,30,44100),22050)

    def test_bad_schema_format_playback_and_feedback_rejected(self):
        originals=copy.deepcopy(self.cfg)
        for mutate in [lambda c:c.update(schemaVersion=1),lambda c:c['format'].update(frameCount=21),lambda c:c['preview'].update(playbackStartFrame=1),lambda c:c['preview'].update(playbackStartFrame=False),lambda c:c['preview'].update(frames=[1,1,5,18]),lambda c:c['camera'].update(projection='auto'),lambda c:c['referenceImages'].append({'referenceIntent':'negative-feedback'})]:
            self.cfg=copy.deepcopy(originals);mutate(self.cfg);self.write()
            with self.assertRaises(ValueError):contract.revisions(self.root)

    def test_dependencies_and_outside_paths_rejected(self):
        (self.root/'scene.js').write_text("import './missing.mjs';")
        with self.assertRaisesRegex(ValueError,'absent'):contract.revisions(self.root)
        for name in ['../outside','/etc/passwd','assets/../../out','assets/.hidden','C:\\outside']:
            with self.assertRaises(ValueError):contract.local_path(self.root,name)
        (self.root/'scene.js').write_text('// fixture')
        outside=self.root.parent/('outside-'+self.root.name);outside.write_text('private fixture')
        try:
            (self.root/'assets/escape.bin').symlink_to(outside)
            with self.assertRaises(ValueError):contract.revisions(self.root)
        finally:outside.unlink()

    def test_reference_hash_and_new_asset_are_bound(self):
        self.cfg['referenceImages']=[{'referenceIntent':'style','assetPath':'assets/frozen.bin','sha256':hashlib.sha256(b'frozen').hexdigest()}];self.write();a=contract.revisions(self.root)
        (self.root/'assets/new.bin').write_bytes(b'new');self.assertNotEqual(a['visualRevision'],contract.revisions(self.root)['visualRevision'])
        (self.root/'assets/frozen.bin').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'reference hash'):contract.revisions(self.root)

    def test_recursive_asset_glob_binds_nested_files(self):
        (self.root/'assets/fonts').mkdir();nested=self.root/'assets/fonts/frozen.bin';nested.write_bytes(b'font fixture')
        a=contract.revisions(self.root);self.assertIn('assets/fonts/frozen.bin',a['inputs']['assets'])
        nested.write_bytes(b'changed font fixture');self.assertNotEqual(a['visualRevision'],contract.revisions(self.root)['visualRevision'])

    def test_hidden_finder_cache_does_not_change_glob(self):
        a=contract.revisions(self.root);(self.root/'assets/.DS_Store').write_bytes(b'cache')
        self.assertEqual(a,contract.revisions(self.root))


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();base=Path(self.tmp.name);self.root=base/'project';self.root.mkdir();fixture(self.root)
        self.work=base/'.agent-work/fixture';self.http=server.create_server(self.root,self.work)
        self.thread=threading.Thread(target=lambda:self.http.serve_forever(poll_interval=.01),daemon=True);self.thread.start()
        self.base=f'http://127.0.0.1:{self.http.server_port}';self.state=self.get('/api/state')[1]
        self.image=Image.new('RGBA',(8,8),(255,252,245,255));stream=io.BytesIO();self.image.save(stream,format='PNG');self.png=stream.getvalue();self.pixel=hashlib.sha256(self.image.tobytes()).hexdigest()
    def tearDown(self):self.http.shutdown();self.http.server_close();self.thread.join();self.tmp.cleanup()
    def get(self,path):
        try:
            with urllib.request.urlopen(self.base+path) as r:return r.status,json.load(r) if path=='/api/state' else r.read()
        except urllib.error.HTTPError as e:return e.code,e.read()
    def post(self,path,body=None,headers=None):
        h={'Origin':self.base,'Content-Type':'image/png','X-Memphis-Token':self.state['token'],'X-Visual-Revision':self.state['visualRevision'],'X-Audio-Plan-Revision':self.state['audioPlanRevision'],'X-Pixel-SHA256':self.pixel}
        h.update(headers or {})
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base+path,data=self.png if body is None else body,headers=h,method='POST')) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)

    def test_preview_only_full_gate_and_real_approval(self):
        self.assertEqual(self.post('/api/frame/1')[0],200)
        self.assertEqual(self.post('/api/frame/2')[0],423)
        self.assertEqual(self.post('/api/frame/1',headers={'X-Export-Mode':'full'})[0],423)
        for i in self.state['preview']['frames']:self.assertEqual(self.post('/api/frame/'+str(i))[0],200)
        r=permission(self.state);r['samplePixelHashes']={str(i):self.pixel for i in self.state['preview']['frames']}
        (self.root/'review.json').write_text(json.dumps(r))
        code,data=self.post('/api/frame/2',headers={'X-Export-Mode':'full'});self.assertEqual(code,200);self.assertEqual(data['pixelSha256'],self.pixel)
        self.assertTrue((Path(self.state['framesDirectory'])/'000002.png').is_file())
        self.assertFalse((self.root/'preview/frame-000002.png').exists())

    def test_full_gate_checks_actual_sample_files_not_only_digest_strings(self):
        r=permission(self.state);r['samplePixelHashes']={str(i):self.pixel for i in self.state['preview']['frames']}
        (self.root/'review.json').write_text(json.dumps(r))
        self.assertFalse(self.get('/api/state')[1]['approved'])
        self.assertEqual(self.post('/api/frame/2',headers={'X-Export-Mode':'full'})[0],423)
        for i in self.state['preview']['frames']:self.assertEqual(self.post('/api/frame/'+str(i))[0],200)
        self.assertTrue(self.get('/api/state')[1]['approved'])
        Image.new('RGBA',(8,8),(1,2,3,255)).save(self.root/'preview/frame-000001.png')
        self.assertFalse(self.get('/api/state')[1]['approved'])
        self.assertEqual(self.post('/api/frame/2',headers={'X-Export-Mode':'full'})[0],423)

    def test_work_directory_cannot_be_claimed_by_another_project(self):
        other=self.root.parent/'other-project';other.mkdir();fixture(other)
        with self.assertRaisesRegex(ValueError,'another project'):server.create_server(other,self.work)

    def test_security_headers_and_stale_revision(self):
        for headers,want in [({'Origin':'http://example.invalid'},403),({'X-Memphis-Token':'wrong'},403),({'X-Visual-Revision':'0'*64},409),({'Content-Type':'text/plain'},415),({'X-Pixel-SHA256':'0'*64},400)]:
            self.assertEqual(self.post('/api/frame/1',headers=headers)[0],want)
        self.assertEqual(self.post('/api/frame/-1')[0],400);self.assertEqual(self.post('/api/frame/20')[0],400)
        self.assertEqual(self.post('/api/approve',b'{}',{'Content-Type':'application/json'})[0],404)
        self.assertFalse((self.root/'review.json').exists())

    def test_bad_png_alpha_size_and_dimensions(self):
        self.assertEqual(self.post('/api/frame/1',b'not PNG')[0],400)
        self.assertEqual(self.post('/api/frame/1',b'')[0],413)
        for image in [Image.new('RGBA',(7,8),(1,2,3,255)),Image.new('RGBA',(8,8),(1,2,3,0))]:
            stream=io.BytesIO();image.save(stream,format='PNG');self.assertEqual(self.post('/api/frame/1',stream.getvalue())[0],400)

    def test_preview_finish_retains_partial_but_clears_full_approval(self):
        partial={'elements':['vehicles'],'scope':'appearance','userMessage':'fixture accepted car'}
        (self.root/'review.json').write_text(json.dumps({**permission(self.state),'acceptedElements':[partial]}))
        for i in self.state['preview']['frames']:self.assertEqual(self.post('/api/frame/'+str(i))[0],200)
        Image.new('RGB',(16,16),'white').save(self.root/'preview/contact-sheet.png')
        data={'checks':CHECKS,'samplePixelHashes':{str(i):self.pixel for i in self.state['preview']['frames']}}
        bad=copy.deepcopy(data);bad['checks']['startsAtZero']=False
        self.assertEqual(self.post('/api/preview/finish',json.dumps(bad).encode(),{'Content-Type':'application/json'})[0],400)
        self.assertEqual(self.post('/api/preview/finish',json.dumps(data).encode(),{'Content-Type':'application/json'})[0],200)
        r=json.loads((self.root/'review.json').read_text());self.assertEqual(r['acceptedElements'],[partial]);self.assertIsNone(r['fullApproval']);self.assertEqual(r['status'],'awaiting_approval')
        self.assertFalse(self.get('/api/state')[1]['approved'])

    def test_read_path_and_output_symlink_escape(self):
        outside=self.root.parent/'secret.txt';outside.write_text('private fixture');(self.root/'escape.txt').symlink_to(outside)
        self.assertEqual(self.get('/escape.txt')[0],403);self.assertEqual(self.get('/%2e%2e/secret.txt')[0],403)
        (self.root/'preview').mkdir();(self.root/'preview/frame-000001.png').symlink_to(outside)
        self.assertEqual(self.post('/api/frame/1')[0],400);self.assertEqual(outside.read_text(),'private fixture')


class MediaAndSkillTests(unittest.TestCase):
    def test_loudnorm_tail_and_silence(self):
        self.assertEqual(media.loudnorm_json('log\n{"input_i":"-18.0","input_tp":"-3.0"}\nfinal summary')['input_i'],'-18.0')
        with self.assertRaises(ValueError):media.loudnorm_json('{"input_i":"-inf","input_tp":"-inf"}')
    def test_nondefault_stream_metadata(self):
        fmt={'width':640,'height':360,'fps':30,'frameCount':240,'durationSeconds':8};audio={'enabled':True,'sampleRate':44100,'channels':1}
        p={'streams':[{'codec_type':'video','width':640,'height':360,'codec_name':'h264','pix_fmt':'yuv420p','avg_frame_rate':'30/1','nb_frames':'240','duration':'8.0','start_time':'0'}, {'codec_type':'audio','codec_name':'aac','sample_rate':'44100','channels':1,'duration':'8.0','start_time':'0'}]}
        self.assertEqual(media.validate_streams(p,fmt,audio)['audioSamplesPerChannel'],352800)
        p['streams'][0]['avg_frame_rate']='60/1'
        with self.assertRaises(ValueError):media.validate_streams(p,fmt,audio)
    def test_matching_chroma_baseline_is_distinct_from_source_rgb(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            for name,color in [('source',(255,0,0)),('baseline',(240,10,10)),('encoded',(239,10,10))]:Image.new('RGB',(4,4),color).save(d/(name+'.png'))
            r=media.compare_sample(d/'source.png',d/'baseline.png',d/'encoded.png');self.assertGreater(r['codecPsnrDb'],r['sourceRgbPsnrDb'])
    def test_skill_versions_and_local_links(self):
        import re
        self.assertIn('version: "1.1.0"',(SKILL/'SKILL.md').read_text())
        self.assertEqual(json.loads((SKILL/'assets/scene-template.json').read_text())['styleVersion'],'1.1.0')
        for file in [SKILL/'SKILL.md',*(SKILL/'references').glob('*.md')]:
            for link in re.findall(r'\[[^\]]*\]\(([^)]+)\)',file.read_text()):
                if not link.startswith(('http:','https:','#')):self.assertTrue((file.parent/link).is_file(),(file,link))


if __name__=='__main__':unittest.main()
