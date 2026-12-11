#!/usr/bin/env python3
"""Offline integration tests using synthetic local fixtures, not actual pdoom source."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
from ensure_pdoom import CORE, URL, inspect, locate, create_project
from compare_engine import compare

def run(*args, **kwargs):
    return subprocess.run(args,check=True,capture_output=True,text=True,**kwargs).stdout.strip()

def fixture(root, git_repo=False):
    for file in CORE:
        p=root/file;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('fixture: '+file+'\n',encoding='utf-8')
    if git_repo:
        run('git','init','-q',str(root))
        run('git','-C',str(root),'add','.')
        run('git','-C',str(root),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
        run('git','-C',str(root),'remote','add','origin',URL)

class BootstrapTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name).resolve();self.home=self.base/'home';self.home.mkdir();self.ws=self.base/'workspace';self.ws.mkdir()
    def tearDown(self): self.temp.cleanup()
    def test_home_default_and_existing(self):
        with patch('pathlib.Path.home',return_value=self.home):
            target=self.home/'pdoom-video';self.assertEqual(locate(self.ws),(target,True))
            fixture(target);self.assertEqual(locate(self.ws),(target,False));self.assertEqual(inspect(target)['kind'],'archive')
    def test_workspace_checkout(self):
        root=self.ws/'pdoom-video';fixture(root,True)
        with patch('pathlib.Path.home',return_value=self.home):self.assertEqual(locate(self.ws),(root,False))
        self.assertEqual(inspect(root)['origin'],URL)
    def test_invalid_existing_home_refused(self):
        (self.home/'pdoom-video').mkdir()
        with patch('pathlib.Path.home',return_value=self.home), self.assertRaises(RuntimeError): locate(self.ws)
    def test_git_dirty_isolation_and_hashes(self):
        root=self.base/'ref';fixture(root,True);f='app/src/engine/gl.ts';(root/f).write_text('uncommitted change')
        r=inspect(root);self.assertTrue(r['dirty']);target=self.ws/'creative';create_project(root,target,r)
        self.assertEqual((root/f).read_text(),'uncommitted change');self.assertTrue((target/f).read_text().startswith('fixture:'))
        self.assertEqual(compare(root,target,r['revision'])['counts']['modified'],0)
        (target/f).write_text('new adaptation');self.assertEqual(compare(root,target,r['revision'])['counts']['modified'],1)
        (target/f).unlink();self.assertEqual(compare(root,target,r['revision'])['counts']['missing'],1)
        with patch('pathlib.Path.home',return_value=self.home):self.assertEqual(locate(target),(root,False))
        with self.assertRaises(RuntimeError):create_project(root,target,r)
    def test_archive_copy_and_no_overwrite(self):
        root=self.base/'archive';fixture(root);r=inspect(root);target=self.ws/'creative';create_project(root,target,r)
        self.assertEqual(compare(root,target)['counts']['modified'],0)
        with self.assertRaises(RuntimeError):create_project(root,target,r)
    def test_unrelated_git_origin_rejected(self):
        root=self.base/'ref';fixture(root,True);run('git','-C',str(root),'remote','set-url','origin','https://example.invalid/repo')
        with self.assertRaises(RuntimeError):inspect(root)
    def test_clone_path_using_local_fixture_url_rewrite(self):
        # Exercise real clone branch without network by mapping canonical URL to a local fixture only for this subprocess.
        src=self.base/'fixture-remote';fixture(src,True);dest=self.home/'pdoom-video';project=self.ws/'film'
        env=dict(os.environ,GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0=f'url.{src.as_uri()}.insteadOf',GIT_CONFIG_VALUE_0=URL)
        raw=run(sys.executable,str(SCRIPTS/'ensure_pdoom.py'),'--workspace',str(self.ws),'--repo',str(dest),'--project',str(project),env=env)
        r=json.loads(raw);self.assertTrue(r['cloned_this_run']);self.assertEqual(r['origin'],URL);self.assertTrue((project/'app/src/engine/scene.ts').exists())
        self.assertEqual(compare(dest,project,r['revision'])['counts']['missing'],0)
    def test_offline_missing_fails(self):
        r=subprocess.run([sys.executable,str(SCRIPTS/'ensure_pdoom.py'),'--repo',str(self.base/'absent'),'--no-clone'],capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0);self.assertIn('clone required',r.stderr);self.assertFalse((self.base/'absent').exists())

if __name__=='__main__':unittest.main(verbosity=2)
