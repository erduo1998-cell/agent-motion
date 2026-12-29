"""离线小样。只生成低电平测试噪声用于音轨对比，不使用任何作品素材。"""
import argparse, json, os, subprocess as sp, sys, tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
os.chdir(root)
ff=["ffmpeg","-nostdin","-v","error","-n"]
py=[sys.executable,"-B"]
def run(*cmd):
    sp.run(list(map(str,cmd)),check=True)

def audio(path):
    return sp.check_output(["ffmpeg","-nostdin","-v","error","-i",str(path),"-map","0:a:0","-c","copy","-f","adts","-"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--portable",action="store_true")
    args=p.parse_args()
    (root/"work").mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix="本机试做-",dir=root/"work"))
    voice,mix,clean,sub,layout,cues,alpha=[folder/k for k in ("测试.wav","混音.wav","无字.mp4","有字.mp4","画面.json","文字.json","字幕")]
    run(*ff,"-f","lavfi","-i","anoisesrc=duration=3:color=pink:amplitude=0.008:sample_rate=48000:seed=87",voice)
    run(*py,"工具/声音/混音.py","--voice",voice,"--output",mix)
    run(*ff,"-f","lavfi","-i","color=c=0x162529:s=960x540:r=30:d=3,drawbox=x=0:y=0:w=iw:h=ih:c=0xfffdf7:t=fill:enable='gte(t,1.5)'",
        "-i",mix,"-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-ar","48000",clean)
    layout.write_text(json.dumps({"narration_ranges":[[0,30],[60,90]],"ink_ranges":[[45,90]]}),encoding="utf-8")
    cues.write_text(json.dumps([{"start":a,"end":a+30,"zh":"让画面先说一句","en":"Let the picture speak first."} for a in (0,60)]),encoding="utf-8")
    command=py+["工具/字幕/render_alpha.py","--source",clean,"--layout",layout,"--cues",cues,"--output-dir",alpha]
    run(*command,"--check-only")
    run(*command, *(["--portable"] if args.portable else []))
    run(*ff,"-i",clean,"-i",alpha/"中英字幕 Alpha.mov","-filter_complex","[0:v][1:v]overlay=format=auto:alpha=straight,format=yuv420p[v]",
        "-map","[v]","-map","0:a:0","-c:v","libx264","-c:a","copy",sub)
    if not audio(clean) or audio(clean)!=audio(sub):raise ValueError("两版音轨不同")
    import numpy as np
    def frames(path):
        return np.frombuffer(sp.check_output(["ffmpeg","-v","error","-i",str(path),"-vf","select=eq(n\\,15)+eq(n\\,45)+eq(n\\,75)",
            "-fps_mode","passthrough","-pix_fmt","gray","-f","rawvideo","-"]),np.uint8).reshape(3,540,960).astype(float)
    counts=(abs(frames(sub)-frames(clean))>50).sum(axis=(1,2))
    if not (counts[0]>100 and counts[1]<10 and counts[2]>100):raise ValueError("检查字幕显示及中间留白"+str(counts))
    for f in [clean,sub]:
        info=json.loads(sp.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(f)]))
        v=next(x for x in info["streams"] if x["codec_type"]=="video")
        if v.get("nb_frames")!="90" or v["r_frame_rate"]!="30/1":raise ValueError("视频帧数或帧率错误")
    print("通过。两版各 90 帧，音频数据包一致。亮暗底可见，留白段为空。",folder)
if __name__=="__main__":main()
