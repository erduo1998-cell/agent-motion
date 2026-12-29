"""Exercise the public installer with local copies in place of GitHub HTTP responses."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install

FLOWS = json.loads((ROOT/'workflows/catalog.json').read_text(encoding='utf8'))['workflows']


class ProjectInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name)
        self.dest = self.parent / '我的 视频制作'
        self.dest.mkdir()
        self.urls = []

    def remote(self, url, timeout):
        self.urls.append(url)
        return io.BytesIO((ROOT/'downloads'/url.split('/')[-1]).read_bytes())

    def deploy(self, *extra, target=None):
        args = ['install.py', '--target', str(target or self.dest), '--files-only', *extra]
        with patch.object(install.urllib.request, 'urlopen', self.remote), patch.object(sys,'argv',args):
            install.main()

    def test_default_network_and_files(self):
        (self.dest / '原稿.md').write_bytes(b'keep')
        self.deploy()
        self.assertEqual(self.urls, [install.BASE+'studio.zip'])
        self.assertTrue((self.dest/'启动.py').is_file())
        self.assertFalse((self.dest/'studio').exists())
        self.assertEqual(len(list((self.dest/'案例/源码').rglob('*.txt'))), 1212)
        self.assertEqual((self.dest/'原稿.md').read_bytes(), b'keep')
        for name in ['.agents', 'node_modules','workflows','package.json']+[w['directory'] for w in FLOWS]:
            self.assertFalse((self.dest/name).exists())
        self.assertFalse(any(self.dest.rglob('*.mp4')))
        self.assertFalse(any(self.dest.rglob('SKILL.md')))
        prefs = self.dest/'.runtime/偏好.json'
        prefs.parent.mkdir()
        prefs.write_bytes(b'{"music":"off"}')
        self.deploy()
        self.assertEqual(prefs.read_bytes(),b'{"music":"off"}')
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.deploy('--workflow','paperstage',target=self.dest/'child')
        self.assertFalse((self.dest/'child').exists())

    def test_conflict_before_write(self):
        custom = self.dest/'AGENTS.md'
        custom.write_bytes(b'keep')
        with self.assertRaises(ValueError):
            self.deploy()
        self.assertEqual(list(self.dest.iterdir()),[custom])
        self.assertEqual(custom.read_bytes(),b'keep')

    def test_checksum_before_write(self):
        with patch.dict(install.SHA256, studio='0'*64), self.assertRaises(ValueError):
            self.deploy()
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_each_separate(self):
        for flow in FLOWS:
            with self.subTest(flow=flow['id']):
                self.urls.clear()
                project = self.parent / flow['id']
                self.deploy('--workflow', flow['id'], target=project)
                self.assertEqual(self.urls, [install.BASE + flow['id']+'.zip'])
                self.assertFalse((project/'启动.py').exists())
                self.assertEqual({x.parent.name for x in (project/'.agents/skills').glob('*/SKILL.md')},
                                 {s['id'] for s in flow['skills']})
                for other in FLOWS:
                    self.assertEqual((project/other['directory']).exists(),other==flow)
                res = subprocess.run(['node','scripts/workflows.mjs','enable',flow['id']],
                                     cwd=project,capture_output=True)
                self.assertEqual(res.returncode,0,res.stderr)

    def test_only_current_workflows_are_installable(self):
        allowed = {'template-library', 'ai-shots', 'story-film', 'paperstage'}
        self.assertEqual(set(install.SHA256), allowed | {'studio'})
        self.assertEqual({flow['id'] for flow in FLOWS}, allowed)
        self.assertEqual({p.stem for p in (ROOT/'downloads').glob('*.zip')}, set(install.SHA256))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.deploy('--workflow', 'talk-motion')
        self.assertEqual(self.urls, [])
        self.assertEqual(list(self.dest.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
