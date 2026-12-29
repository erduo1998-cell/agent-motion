"""Distinguish isolated colour changes from transitions and intentional flashes."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'工具'))
from 闪帧 import CELLS, inspect, plans, scan


def solid(values):
    return np.broadcast_to(np.array(values, dtype=np.uint8)[:,None], (len(values), CELLS, 3)).copy()


def read(frames, plan=None):
    return inspect(frames,np.arange(len(frames))/60,plan)


def plan(start=4,end=5,rgb=(255,255,255)):
    return dict(video='a.mp4',frames=12,events=[dict(start=start,end=end,rgb=list(rgb),reason='镜头内闪光')])


class FlashTests(unittest.TestCase):
    def test_white_colour_white(self):
        x = np.full((12,CELLS,3),255,np.uint8)
        x[4] = [216,9,28]
        event, = read(x)
        self.assertEqual((event['start'],event['end'],event['status']),(4,5,'待核对'))

    def test_equal_luma(self):
        # Rec.709 luma of these two colours differs by less than one 8-bit step.
        x = solid([[255,0,0]]*12)
        x[4] = [0,76,0]
        self.assertEqual(read(x)[0]['kind'],'变色')

    def test_same_average_spatial_change(self):
        x = np.zeros((12,CELLS,3),np.uint8)
        x[:,:CELLS//2] = 230
        x[4] = 230-x[4]
        self.assertEqual(read(x)[0]['start'],4)

    def test_easing_cuts_motion_and_title(self):
        for y in ([0,0,1,2,5,16,79,187,231,248,255,255],
                  [0]*6+[255]*6, [18]*6+[234]*6+[18]*6,
                  [50,50,52,61,92,140,169,169,140,92,61,52,50,50]):
            self.assertEqual(read(solid([[n,n,n] for n in y])),[])
        x = np.full((12,CELLS,3),210,np.uint8)
        for i in range(12):
            x[i,5*i:5*i+20] = 0
        self.assertEqual(read(x),[])

    def test_steady_fade_with_bad_frame(self):
        x = solid([[90+3*i]*3 for i in range(12)])
        x[4] = [20,20,245]
        self.assertEqual(read(x)[0]['start'],4)

    def test_decay_and_two_separate_events(self):
        x = np.full((18,CELLS,3),220,np.uint8)
        for i,k in enumerate([70,70,50,9]):
            x[4+i,:310] -= k
        x[13] = 60
        self.assertEqual([(r['start'],r['end']) for r in read(x)],[(4,8),(13,14)])

    def test_peak_plan_is_scoped(self):
        x = np.zeros((12,CELLS,3),np.uint8)
        x[4] = 255
        for given, result in [(plan(),'符合计划'),(plan(5,6),'待核对'),
                              (plan(4,6),'待核对'),(plan(rgb=(255,0,0)),'待核对')]:
            e, = read(x,plans(given,'a.mp4',12))
            self.assertEqual(e['status'],result)
        for bad in [plan(3,11),plan(-2,0),plan(2,2),plan(rgb=(260,0,0)),
                    dict(plan(),video='old.mp4'),dict(plan(),frames=10)]:
            with self.assertRaises(ValueError):
                plans(bad,'a.mp4',12)

    def test_glitch_inside_planned_flash(self):
        x = np.zeros((12,CELLS,3),np.uint8)
        x[4:7] = 255
        intent = plans(plan(4,7),'a.mp4',12)
        self.assertEqual(read(x,intent)[0]['status'],'符合计划')
        x[5] = [255,0,0]
        self.assertEqual(read(x,intent)[0]['status'],'待核对')

    def test_decode_pts_and_original_intact(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/'测试 片.mkv'
            x = np.zeros((12,18,32,3),np.uint8)
            x[4] = 255
            subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','rgb24',
                            '-s','32x18','-framerate','30','-i','pipe:0','-vf',
                            "setpts='PTS+if(gte(N,4),2,0)'",'-fps_mode','passthrough',
                            '-c:v','ffv1',str(src)],input=x.tobytes(),check=True)
            digest = hashlib.sha256(src.read_bytes()).digest()
            r = scan(src)
            self.assertEqual((r['frames'],r['review']),(12,1))
            self.assertAlmostEqual(r['events'][0]['seconds'],.20,places=3)
            self.assertEqual(digest,hashlib.sha256(src.read_bytes()).digest())
