"""Portable audition mix from zero-based, time-aligned local stems. Preserve source stems."""
import argparse, json, os, subprocess as sp, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PREF=ROOT/".runtime"/"偏好.json"
defaults={"balanced":(-12,-7),"voice":(-16,-10),"cinema":(-9,-6)}

def mix(voice,output,music=None,fx=None,profile=None,music_db=None,fx_db=None,licensed=False):
    prefs=json.loads(PREF.read_text(encoding="utf-8")) if PREF.exists() else {}
    profile=profile or prefs.get("mix","balanced")
    if music and prefs.get("music")=="off":
        raise ValueError("本项目选择不配乐。请先确认本期是否改动。")
    if music and any(Path(music).resolve()==Path(f).resolve() for f in prefs.get("references",[])):
        raise ValueError("参考曲不能自动进入混音，请另选已获授权的配乐。")
    if (music or fx) and not licensed:
        raise ValueError("先核实配乐、音效使用权并保留来源，确认后加 --rights-checked。")
    levels=defaults[profile]
    tracks=[("voice",voice,0),("music",music,music_db if music_db is not None else levels[0]),
            ("fx",fx,fx_db if fx_db is not None else levels[1])]
    tracks=[(k,Path(p).resolve(),g) for k,p,g in tracks if p]
    output=Path(output)
    record=output.with_suffix(".mix.json")
    if output.suffix.lower()!=".wav" or output.exists() or record.exists():
        raise ValueError("请指定新的 WAV 输出路径。")
    inputs=[];graph=[]
    for i,(role,path,db) in enumerate(tracks):
        if not path.is_file() or not -100<=db<=18:raise ValueError("检查分轨路径和增益")
        inputs+=["-i",str(path)]
        graph.append(f"[{i}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS,volume={db}dB[x{i}]")
    graph.append("".join(f"[x{i}]" for i in range(len(tracks)))+
        f"amix=inputs={len(tracks)}:duration=longest:normalize=0,alimiter=limit=0.94:level=0:latency=1[out]")
    output.parent.mkdir(parents=True,exist_ok=True)
    sp.run(["ffmpeg","-v","error","-nostdin","-n",*inputs,"-filter_complex",";".join(graph),"-map","[out]",
            "-map_metadata","-1","-ar","48000","-c:a","pcm_s24le",str(output)],check=True)
    record.write_text(json.dumps({"profile":profile,"tracks":[{"role":k,"file":p.name,"gain_db":db}
                  for k,p,db in tracks]},ensure_ascii=False,indent=2),encoding="utf-8")
    print("试听混音已导出。请实听旁白、乐句转折和尾音，并按平台检查响度及真峰值。")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voice",type=Path,required=True)
    p.add_argument("--music",type=Path)
    p.add_argument("--fx",type=Path)
    p.add_argument("--profile",choices=defaults)
    p.add_argument("--music-db",type=float)
    p.add_argument("--fx-db",type=float)
    p.add_argument("--rights-checked",dest="licensed",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    try:mix(**vars(p.parse_args()))
    except ValueError as exc:p.error(str(exc))
