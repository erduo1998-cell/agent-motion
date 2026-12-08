"""Camera handoff and optional native renderer regression, called by npm test."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / '04-故事短片/tools/blender-capability'
sys.path.insert(0, str(TOOLS))
import camera_exposure as camera
import camera_repair as repair

A, B, P = 'a' * 64, 'b' * 64, 'd' * 64


def old_record():
    return dict(source_version=2, blend_sha256=A, preview_sha256=P, blender_frames_inclusive=[1, 16],
                render_inputs={'blend_sha256': A}, frame_sources=[{'frames': [1, 16], 'source': 'rendered'}])


class ProofTests(unittest.TestCase):
    def test_historical_v2_same_source_only(self):
        r = old_record()
        camera.verify_preview_frame_sources(r)
        r['frame_sources'] = camera._frame_sources(1, 16, [(5, 11)])
        r['reused_from'] = {'blend_sha256': A, 'preview_sha256': P, 'receipt_sha256': B}
        camera.verify_preview_frame_sources(r)
        r['reused_from']['blend_sha256'] = B
        with self.assertRaises(ValueError):
            camera.verify_preview_frame_sources(r)
        r['reused_from'].update(blend_sha256=A, repair={})
        with self.assertRaises(ValueError):
            camera.verify_preview_frame_sources(r)
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / 'old.mp4'
            clip.write_bytes(b'v2')
            record = old_record()
            record['preview_sha256'] = camera.file_sha(clip)
            Path(str(clip) + '.source.json').write_text(json.dumps(record))
            self.assertIsNone(camera._prior_preview(clip, record['render_inputs'])[0])

    def test_changed_handles_and_shutter_expand_span_and_proof(self):
        before = [[i, 0, i-.1, 0, i+.1, 0] for i in (1, 5, 7, 8, 9, 11, 16)]
        after = copy.deepcopy(before)
        after[3][1] = 3
        proof = dict(method=repair.METHOD, base_sha256=A, result_sha256=B, channel='location',
                     component=0, frame=8, shutter=.35, before=before, after=after, affected=[[5, 11]])
        self.assertEqual(repair.verify(proof, A, B, [1, 16]), [[5, 11]])
        # An automatic handle at the preceding key moved too. The original window is now insufficient.
        after[2][5] = .5
        with self.assertRaises(ValueError):
            repair.verify(proof, A, B, [1, 16])
        self.assertEqual(repair.influence(before, after, [1, 16], .35), [[3, 11]])
        proof['affected'] = [[3, 11]]
        inputs = {'blend_sha256': B}
        r = dict(source_version=3, blend_sha256=B, render_inputs=inputs, blender_frames_inclusive=[1, 16],
                 requested_ranges=[[8, 8]], frame_sources=camera._frame_sources(1, 16, [(5, 11)]),
                 reused_from=dict(blend_sha256=A, preview_sha256=P, receipt_sha256=B, repair=proof,
                                  preview_file='old.mp4', base_file='base.blend',
                                  environment_sha256=camera.environment(inputs)))
        for row in r['frame_sources']:
            if row['source'] == 'reused':
                row.update(old_pixels_sha256=A, new_pixels_sha256=A)
        with self.assertRaisesRegex(ValueError, '快门影响'):
            camera.verify_preview_frame_sources(r)
        r['frame_sources'] = camera._frame_sources(1, 16, [(3, 11)])
        for row in r['frame_sources']:
            if row['source'] == 'reused':
                row.update(old_pixels_sha256=A, new_pixels_sha256=A)
        camera.verify_preview_frame_sources(r)
        r['frame_sources'][0]['new_pixels_sha256'] = B
        with self.assertRaises(ValueError):
            camera.verify_preview_frame_sources(r)


@unittest.skipUnless(os.environ.get('AGENT_MOTION_BLENDER'), 'Blender unavailable')
class RealBlenderTest(unittest.TestCase):
    def test_changed_master_and_checked_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            def run(*args):
                result = subprocess.run([os.environ['AGENT_MOTION_BLENDER'], '-b', '--factory-startup',
                                         '--disable-autoexec', *map(str, args)], stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, timeout=150)
                self.assertEqual(result.returncode, 0, result.stdout[-4000:])
            def shot(blend, output, *flags):
                clip = d / output
                run(d / blend, '--python-exit-code', '1', '-P', TOOLS / 'camera_exposure.py', '--',
                    '--render-preview', clip, *flags)
                return json.loads(Path(str(clip) + '.source.json').read_text())
            run('--python-exit-code', '1', '-P', Path(__file__).with_name('story-camera-blender.py'), '--', d)
            shot('base.blend', 'before.mp4')
            previous, current = d / 'before.mp4', d / 'after.mp4'
            options = ['--reuse-preview', previous, '--changed-ranges', '8']
            r = shot('base.blend', 'after.mp4', *options, '--repair-key', 'location,0,8,3',
                     '--save-revision', d / 'after.blend')
            self.assertNotEqual(camera.file_sha(d / 'base.blend'), camera.file_sha(d / 'after.blend'))
            run(d / 'after.blend', '--python-exit-code', '1', '--python-expr',
                'import bpy; s = bpy.context.scene; s.frame_set(8); assert abs(s.camera.location.x - 3) < 1e-5')
            self.assertEqual([(r['source'], r['frames']) for r in r['frame_sources']],
                             [('reused', [1, 4]), ('rendered', [5, 11]), ('reused', [12, 16])], r.get('reuse_fallback'))
            camera.verify_reuse_files(r, current, d)
            self.assertNotEqual(camera.pixel_hashes(previous)[7], camera.pixel_hashes(current)[7])
            dirty = shot('dirty.blend', 'dirty.mp4', *options)
            self.assertEqual(dirty['frame_sources'], [{'frames': [1, 16], 'source': 'rendered'}])
            self.assertIn('reuse_fallback', dirty)
            forged = copy.deepcopy(r)
            forged['frame_sources'][0].update(old_pixels_sha256=A, new_pixels_sha256=A)
            with self.assertRaisesRegex(ValueError, '交付影片'):
                camera.verify_reuse_files(forged, current, d)
            # Old receipt and editable parent remain part of the camera handoff.
            (d / 'base.blend').write_bytes(b'unrelated scene')
            with self.assertRaisesRegex(ValueError, '旧工程'):
                camera.verify_reuse_files(r, current, d)
            receipt = Path(str(previous) + '.source.json')
            receipt.write_text(receipt.read_text() + '\n')
            with self.assertRaisesRegex(ValueError, '被替换'):
                camera.verify_reuse_files(r, current, d)


if __name__ == '__main__':
    unittest.main()
