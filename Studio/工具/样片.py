"""在无声代理片上按帧定位和重剪。原片保留。"""
import argparse, hashlib, json, subprocess as sp, sys
from pathlib import Path
CASES=Path(__file__).resolve().parents[1]/"案例"
META=json.loads((CASES/"样片时间线.json").read_text(encoding="utf-8"))

def check(key,folder):
    path=folder/(key+".mp4")
    if not path.is_file():
        raise ValueError(f"尚未安装 {key}。请把样片文件夹放入 案例/ 或用 --dir 指定目录。")
    data=META[key]
    with path.open("rb") as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024**2),b""):h.update(chunk)
    if h.hexdigest()!=data["sha256"]:raise ValueError("文件版本不匹配 "+key)
    streams=json.loads(sp.check_output(["ffprobe","-v","error","-show_streams","-of","json",path]))["streams"]
    if len(streams)!=1 or streams[0]["codec_type"]!="video" or int(streams[0]["nb_frames"])!=data["frames"]:
        raise ValueError("流或帧数不匹配 "+key)
    return path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dir",type=Path,default=CASES/"样片")
    p.add_argument("--film",choices=list(META))
    p.add_argument("--marks",action="store_true")
    p.add_argument("--check",action="store_true")
    p.add_argument("--cut",type=float,nargs=2,action="append",metavar=("START","END"))
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    if a.cut and (not a.film or not a.out):p.error("指定 --film 和 --out")
    keys=[a.film] if a.film else list(META)
    for key in keys:
        m=META[key]
        if a.check or a.cut:src=check(key,a.dir)
        print(key,m["note"],m["frames"],"帧")
        if a.marks:
            for item in m["markers"]:print(round(item["frame"]/m["fps"],3),item["name"])
    if not a.cut:return
    sidecar=a.out.with_suffix(".edit.json")
    if a.out.suffix.lower()!=".mp4" or a.out.exists() or sidecar.exists():p.error("指定新 MP4 路径")
    ranges=[(round(x*m["fps"]),round(y*m["fps"])) for x,y in a.cut]
    if not all(0<=x<y<=m["frames"] for x,y in ranges):p.error("检查起止点和成片长度")
    inputs=[];graph=[]
    for i,(x,y) in enumerate(ranges):
        inputs+=["-ss",f"{x/m['fps']:.9f}","-i",str(src)]
        graph.append(f"[{i}:v]trim=end_frame={y-x},setpts=PTS-STARTPTS[v{i}]")
    graph.append("".join(f"[v{i}]" for i in range(len(ranges)))+f"concat=n={len(ranges)}:v=1:a=0[out]")
    a.out.parent.mkdir(exist_ok=True,parents=True)
    sp.run(["ffmpeg","-nostdin","-v","error","-n",*inputs,"-filter_complex",";".join(graph),"-map","[out]",
        "-an","-map_metadata","-1","-map_chapters","-1","-c:v","libx264","-crf","18","-pix_fmt","yuv420p",
        "-movflags","+faststart",str(a.out)],check=True)
    frames=int(sp.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames","-of","csv=p=0",a.out]))
    if frames!=sum(y-x for x,y in ranges):raise ValueError("试剪帧数不符")
    sidecar.write_text(json.dumps({"film":key,"fps":m["fps"],"source_frame_ranges":ranges,"frames":frames},ensure_ascii=False,indent=2),encoding="utf-8")
    print("已导出",a.out,frames,"帧")
if __name__=="__main__":
    try:main()
    except ValueError as exc:sys.exit(str(exc))
