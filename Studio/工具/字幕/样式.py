"""Local font discovery, preferences and comparison proofs. No font binaries are bundled."""
from pathlib import Path
import os, json, sys, subprocess, shutil, logging
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

logging.getLogger("fontTools.ttLib.tables._p_o_s_t").setLevel(logging.ERROR)
ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".runtime"
PREF = STATE / "偏好.json"
DECK = STATE / "可选字幕.json"
SAMPLE = {"zh":"让画面先说一句", "en":"Let the picture speak first."}


def save(file, data):
    file.parent.mkdir(exist_ok=True, parents=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    tmp.replace(file)


def load(file):
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def font_files():
    roots=[ROOT/"本地素材"/"字体", Path.home()/".fonts",Path.home()/".local/share/fonts"]
    if sys.platform=="darwin":
        roots += [Path("/System/Library/Fonts"),Path("/Library/Fonts"),Path.home()/"Library/Fonts"]
    elif os.name=="nt":
        roots += [Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts",
                  Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"Microsoft/Windows/Fonts"]
    else:
        roots += [Path("/usr/share/fonts"),Path("/usr/local/share/fonts")]
    files={}
    for d in roots:
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.suffix.lower() in (".otf",".ttf",".ttc",".otc"):
                    files.setdefault(p.name.lower(),p)
    if shutil.which("fc-list"):
        for line in subprocess.run(["fc-list", "--format=%{file}\\n"],capture_output=True,text=True).stdout.splitlines():
            p=Path(line)
            if p.is_file():files.setdefault(p.name.lower(),p)
    return files


def face_name(pair):
    return " ".join(ImageFont.truetype(pair[0],20,index=pair[1]).getname())


def supports(pair, text):
    try:
        with TTFont(pair[0],fontNumber=pair[1],lazy=True) as f:
            table=f.getBestCmap() or {}
            return all(ord(c) in table for c in text if not c.isspace()) and bool(face_name(pair))
    except Exception:
        return False


def choices():
    files=font_files()
    def discover(order,text):
        pool=[]
        for name,index in order:
            if name.lower() in files:
                item=[str(files[name.lower()]),index]
                if supports(item,text):pool.append(item)
        if len(pool)<4:
            for p in files.values():
                item=[str(p),0]
                if item not in pool and supports(item,text):
                    pool.append(item)
                    if len(pool)>=4:break
        if not pool:
            raise SystemExit("缺少可用字体。请让 Agent 安装思源黑体和常规拉丁字体或放入 本地素材/字体 后重试。")
        return pool
    zh=discover([("STHeiti Medium.ttc",1),("Hiragino Sans GB.ttc",2),("Songti.ttc",1),("STHeiti Light.ttc",1),
        ("msyh.ttc",0),("msyhbd.ttc",0),("simsun.ttc",0),("simhei.ttf",0),("NotoSansCJK-Regular.ttc",2),
        ("NotoSerifCJK-Regular.ttc",2),("NotoSansCJK-Bold.ttc",2),("SourceHanSansSC-Regular.otf",0)], SAMPLE["zh"]+"字幕看清每一帧明暗")
    en=discover([("AmericanTypewriter.ttc",3),("Avenir Next.ttc",2),("Baskerville.ttc",4),
        ("HelveticaNeue.ttc",10),("georgia.ttf",0),("segoeui.ttf",0),("times.ttf",0),("arial.ttf",0),
        ("DejaVuSans.ttf",0),("DejaVuSerif.ttf",0)],"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,!?")
    opts={}
    for n,(code,z,e,t) in enumerate([("A",87,62,6),("B",99,60,4),("C",93,65,7),("D",82,54,10)]):
        opts[code]={"zh":zh[n%len(zh)],"en":en[n%len(en)],"sizes":[z,e],"tracking":t}
    return opts


def proof(opts):
    from render_alpha import load_type,place_frame
    # The same 2160 design grid, scaling, baselines and ink as final rendering.
    sheet=Image.new("RGB",(1680,1112),"#ebe9e3")
    draw=ImageDraw.Draw(sheet)
    label=lambda n: ImageFont.truetype(opts["A"]["en"][0],n,index=opts["A"]["en"][1])
    draw.text((50,30),"SUBTITLES    /    01",fill="#202825",font=label(32))
    draw.text((1630,40),"DARK   +   LIGHT",fill="#484f4a",font=label(20),anchor="ra")
    for row,(key,opt) in enumerate(opts.items()):
        render,_=load_type(opt)
        y=106+row*248
        draw.text((50,y),key,fill="#1a2825",font=label(30))
        desc="   /   ".join(face_name(opt[k]).lstrip(".") for k in ("zh","en"))
        draw.text((100,y+5),desc,fill="#303b37",font=label(22))
        for col,(tone,bg) in enumerate([("white","#162529"),("ink","#fffdf7")]):
            layer=place_frame(render(SAMPLE,tone,(1800,2160)),0,.85,2110)
            # Show the lower edge, without enlarging glyphs independently.
            crop=layer.crop((0,1750,1800,2160))
            panel=Image.new("RGBA",crop.size,bg)
            panel.alpha_composite(crop)
            sheet.paste(panel.resize((780,178),Image.Resampling.LANCZOS),(50+800*col,y+47))
    STATE.mkdir(exist_ok=True)
    sheet.save(STATE/"字幕对照.png")
    save(DECK,opts)


def active():
    pref=load(PREF)
    if pref.get("font"):
        if all(Path(pref["font"][x][0]).is_file() for x in ("zh","en")):return pref["font"]
        raise SystemExit("上次选择的字体已不可用，请执行 python 启动.py --preview 重新选择。")
    return choices()["A"]
