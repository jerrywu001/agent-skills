import copy, importlib.util, json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('check_storyboard',ROOT/'scripts/check_storyboard.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class StoryboardV3(unittest.TestCase):
    def setUp(self):self.d=json.loads((ROOT/'assets/storyboard.template.json').read_text())
    def check_error(self,part):self.assertTrue(any(part in e for e in mod.check(self.d)),mod.check(self.d))
    def test_example(self):self.assertEqual(mod.check(self.d),[])
    def test_motif_missing(self):del self.d['motif_plan'];self.check_error('motif_plan')
    def test_intentional_no_motif(self):
        self.d['motif_plan']={'mode':'intentional-none','reason':'independent montage'}
        self.assertEqual(mod.check(self.d),[])
    def test_energy_gap(self):self.d['energy_curve'][1]['start']+=.1;self.check_error('gap or overlap')
    def test_energy_out_of_range(self):self.d['energy_curve'][0]['level']=101;self.check_error('level must be')
    def test_shot_gap(self):self.d['scenes'][1]['shots'][1]['start']+=.1;self.check_error('gap or overlap')
    def test_shot_overlap(self):self.d['scenes'][1]['shots'][1]['start']-=.1;self.check_error('gap or overlap')
    def test_camera_unknown(self):self.d['scenes'][0]['shots'][0]['camera']['primary']='fake';self.check_error('invalid primary')
    def test_camera_bad_type(self):self.d['scenes'][0]['shots'][0]['camera']['primary']=[];self.check_error('invalid primary')
    def test_camera_missing_path(self):del self.d['scenes'][0]['shots'][0]['camera']['path'];self.check_error('camera.path')
    def test_event_time(self):self.d['scenes'][0]['shots'][0]['events'][0]['at']=3;self.check_error('outside shot')
    def test_event_duration(self):self.d['scenes'][0]['shots'][0]['events'][0]['duration']=3;self.check_error('outside shot')
    def test_missing_handoff(self):del self.d['scenes'][1]['transition_in']['handoff'];self.check_error('handoff')
    def test_match_cut_invariant(self):self.d['scenes'][1]['transition_in']['handoff']['invariants']=[];self.check_error('shared invariant')
    def test_typography_text(self):del self.d['scenes'][2]['shots'][0]['typography']['text'];self.check_error('typography text')
    def test_missing_source(self):self.d['scenes'][0]['shots'][0]['source_refs']=[];self.check_error('source_refs')
    def test_missing_review(self):self.d['scenes'][0]['shots'][0]['review']=[];self.check_error('review criteria')
    def test_legacy_explicit_only(self):
        self.d.pop('schema_version');self.d.pop('energy_curve');self.d.pop('motif_plan')
        for s in self.d['scenes']:s.pop('shots');s.pop('motif_state');s['transition_in'].pop('handoff')
        self.check_error('schema_version');self.assertEqual(mod.check(self.d,allow_v2=True),[])
    def test_cut_overlap(self):self.d['scenes'][1]['transition_in']['duration']=.1;self.check_error('cuts cannot overlap')
    def test_all_24_camera_ids(self):
        self.assertEqual(len(mod.CAMERAS-{'custom'}),24)
        catalog=(ROOT/'references/camera-techniques.md').read_text()
        for key in mod.CAMERAS-{'custom'}:self.assertIn('`'+key+'`',catalog)

if __name__=='__main__':unittest.main()
