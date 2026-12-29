"""首次由 Agent 从项目根运行。偏好只写到这份工作区的 .runtime。"""
import argparse, json, os, shutil, subprocess as sp, sys, venv
from pathlib import Path
BASE=Path(__file__).resolve().parent
os.chdir(BASE)
sys.path.insert(0,str(BASE/"工具"/"字幕"))
PY=BASE/".runtime"/"venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
CHECK="import cv2,numpy,PIL,fontTools; from PIL import ImageFont,Image; assert hasattr(Image,'Resampling') and hasattr(ImageFont.FreeTypeFont,'getlength')"


def bootstrap(install):
    if sys.version_info<(3,10):
        raise SystemExit("需要 Python 3.10 或更新版本。")
    if PY.is_file() and Path(sys.prefix).resolve()!=PY.parent.parent.resolve():
        raise SystemExit(sp.call([str(PY),"-B",str(Path(__file__).resolve()),*sys.argv[1:]]))
    if sp.run([sys.executable,"-c",CHECK],capture_output=True).returncode:
        if os.environ.get("VIDEO_BOOTSTRAP_ONCE")=="1":raise SystemExit("依赖安装后仍无法导入，检查解释器及包版本。")
        if not install:raise SystemExit("Python 依赖缺失。请用 --install 在项目中配置。")
        if not PY.exists():
            PY.parent.parent.parent.mkdir(parents=True,exist_ok=True)
            venv.create(PY.parent.parent,with_pip=True)
        sp.run([str(PY),"-m","pip","install","--disable-pip-version-check","-r","requirements.txt"],check=True)
        sp.run([str(PY),"-c",CHECK],check=True)
        os.environ["VIDEO_BOOTSTRAP_ONCE"]="1"
        raise SystemExit(sp.call([str(PY),"-B",str(Path(__file__).resolve()),*sys.argv[1:]]))
    print("项目解释器",sys.executable,flush=True)
    for app in ("ffmpeg","ffprobe"):
        path=shutil.which(app)
        if not path:raise SystemExit(app+" 缺失。请按首次使用指南安装 FFmpeg 套件后再继续。")
        print(sp.check_output([path,"-version"],text=True).splitlines()[0])
    for key,switch,required in [("编码器","-encoders",["libx264","prores_ks","aac"]),
                               ("混音滤镜","-filters",["amix","volume","alimiter","aresample"])]:
        text=sp.check_output(["ffmpeg","-hide_banner",switch],text=True)
        missing=[x for x in required if x not in text.split()]
        if missing:raise SystemExit(key+"缺少 "+", ".join(missing))
    print("自检通过。Blender",shutil.which("blender") or ("已找到" if Path("/Applications/Blender.app").exists() else "按需配置"),
          "｜可用空间",round(shutil.disk_usage(BASE).free/2**30,1),"GiB")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--install",action="store_true",help="在项目虚拟环境补缺失的 Python 包")
    p.add_argument("--preview",action="store_true",help="刷新本机字幕图，保留已选项")
    p.add_argument("--style",choices=list("ABCD"))
    p.add_argument("--music",choices=["reference","auto","off","creator"])
    p.add_argument("--reference",type=Path,action="append",help="本机听感参考，可重复，绝不自动用作配乐")
    p.add_argument("--mix",choices=["balanced","voice","cinema"])
    args=p.parse_args()
    bootstrap(args.install)
    from 样式 import STATE,DECK,PREF,choices,proof,save,load,supports,SAMPLE
    pref=load(PREF)
    if args.preview or not DECK.exists() or not (STATE/"字幕对照.png").is_file():
        proof(choices())
    print("本机字幕对照图",STATE/"字幕对照.png")
    if args.style:
        opt=load(DECK)[args.style]
        if not all(supports(opt[k],SAMPLE[k]) for k in ("zh","en")):
            p.error("字体环境已变，重新运行 --preview")
        pref.update(style=args.style,font=opt)
    if args.reference and args.music not in (None,"reference"):p.error("指定参考时使用 --music reference")
    if args.reference:
        refs=[]
        for path in args.reference:
            path=path.expanduser().resolve()
            if not path.is_file() or not sp.check_output(["ffprobe","-v","error","-select_streams","a:0",
                     "-show_entries","stream=codec_type","-of","csv=p=0",str(path)]).strip():
                p.error("参考文件不存在或没有可读音轨")
            refs.append(str(path))
        pref["references"]=refs
        args.music="reference"
    if args.music:
        pref["music"]=args.music
        if args.music!="reference":pref.pop("references",None)
    if args.mix:pref["mix"]=args.mix
    if pref:
        pref.setdefault("mix","balanced")
        save(PREF,pref)
    for name in ("work","素材","本地素材/字体","本地素材/配乐参考"):
        (BASE/name).mkdir(parents=True,exist_ok=True)
    missing=[]
    if not pref.get("style"):missing.append("字幕 A / B / C / D")
    elif not all(supports(pref["font"][k],SAMPLE[k]) for k in ("zh","en")):
        missing.append("本机字体已变，请刷新 --preview 并重选")
    if not pref.get("music"):missing.append("配乐 参考 / 每期自主选 / 本人选曲 / 无配乐")
    if pref.get("music")=="reference" and not any(Path(x).is_file() for x in pref.get("references",[])):
        missing.append("参考曲待提供，可先剪片，不自动替作者决定正式曲目")
    print(" / ".join(missing) if missing else "已配置。下次直接交付素材即可。")
    print("配置不会切换模型或开始制作。正式制作前必须使用 6.3 Astra 并开启持续模式。按作者经验，3 分钟成片约需 1 小时。")
    print("当前选择", {k:v for k,v in pref.items() if k in ("style","music","mix")})


if __name__=="__main__":main()
