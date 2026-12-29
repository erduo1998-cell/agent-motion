from pathlib import Path
import sys,tempfile,wave,unittest,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"工具"))
from 节奏 import intervals,check,render,captions

class Timing(unittest.TestCase):
    def test_speed(self):
        line=dict(start=0,end=1,type="voice")
        self.assertEqual(list(intervals([{**line,"rate":1.2}],10,10))[0][2],1.2)
        for change in (dict(rate=1.201),dict(rate=-1),dict(rate=1.18,type="original"),dict(start=.1),dict(end=.8),dict(pause=-1)):
            with self.assertRaises(ValueError):
                list(intervals([{**line,**change}],10,10))

    def test_join(self):
        event=dict(id="cut",window=[0,2],anchor=[1,1.4],join=[0,1,.1],read=[1,1.2,.8],bezier=[.2,0,.8,1])
        plan=dict(fps=30,duration=2,events=[event])
        self.assertEqual(len(check(plan)["warnings"]),3)
        event["bezier"]=[-1,0,1,1]
        with self.assertRaises(ValueError):check(plan)

    def bridge_warnings(self, **options):
        bridge=dict(cut=3,span=[2.8,3.7])
        bridge.update(options)
        event=dict(id="室外风声",window=[3,5],bridge=bridge)
        return check(dict(fps=25,duration=5,events=[event]))["warnings"]

    def test_bridge(self):
        self.assertEqual(self.bridge_warnings(lead=.2,tail=.7),[])
        self.assertEqual(self.bridge_warnings(lead=.2),[])
        self.assertEqual(self.bridge_warnings(tail=.7),[])
        self.assertEqual(len(self.bridge_warnings(lead=.4,tail=.8)),2)
        for span,kind in [([2.8,3],"延续"),([3,4],"预入"),(None,"缺少有效声段")]:
            warnings=self.bridge_warnings(span=span)
            self.assertEqual(len(warnings),1)
            self.assertIn(kind,warnings[0])
            self.assertIn("室外风声",warnings[0])
            self.assertIn("3.000",warnings[0])

    def test_bridge_validation(self):
        for options in (dict(cut=0),dict(cut=5),dict(span=[4,3]),dict(span=[2,6]),
                        dict(span=[1]),dict(span=[True,3]),dict(lead=-1),dict(tail=3),
                        dict(lead=4),dict(tail=float("nan"))):
            with self.subTest(options=options),self.assertRaises(ValueError):
                self.bridge_warnings(**options)

    def test_contact_needs_no_bridge(self):
        event=dict(id="按键",window=[0,2],anchor=[1,1])
        self.assertEqual(check(dict(fps=50,duration=2,events=[event]))["warnings"],[])

    def test_pause(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            src,srt,plan,out=(root/f for f in ["src.wav","src.srt","plan.json","result"])
            with wave.open(str(src),"wb") as w:
                w.setparams((1,2,48000,0,"NONE",""))
                w.writeframes(bytes(192000))
            srt.write_text("1\n00:00:00,000 --> 00:00:01,000\n甲\n\n2\n00:00:01,000 --> 00:00:02,000\n乙\n")
            plan.write_text(json.dumps([dict(start=0,end=1,type="voice",pause=.25),dict(start=1,end=2,type="original")]))
            render(src,srt,plan,out)
            self.assertEqual(captions(out/"剪辑参考.srt"),[(0,1000,"甲"),(1250,2250,"乙")])
            with self.assertRaises(FileExistsError):render(src,srt,plan,out)
