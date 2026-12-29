"""Local timing utilities. Times in seconds; source windows are half-open."""
import argparse, bisect, hashlib, json, math, re, subprocess, wave
from pathlib import Path


def require(ok, why):
    if not ok:
        raise ValueError(why)


def number(v):
    require(type(v) in (int, float) and math.isfinite(v), "时间与倍率须为有限数值")
    return v


def parse_time(text):
    h,m,s,ms=map(int,re.split("[:,]",text))
    require(m<60 and s<60,"SRT 时码超出范围")
    return ((h*60+m)*60+s)*1000+ms


def fmt(ms):
    s,milli=divmod(ms,1000)
    m,s=divmod(s,60)
    h,m=divmod(m,60)
    return f"{h:02}:{m:02}:{s:02},{milli:03}"


def captions(path):
    result=[]
    for block in re.split(r"\n\s*\n",path.read_text(encoding="utf-8-sig").strip()):
        lines=block.splitlines()
        require(len(lines)>=3 and lines[0].isdigit(),"需要编号、时间和字幕正文")
        ts=re.fullmatch(r"(\d+:\d\d:\d\d,\d{3})\s+-->\s+(\d+:\d\d:\d\d,\d{3})",lines[1])
        require(ts,"不支持的 SRT 时码")
        a,b=map(parse_time,ts.groups())
        require(0<=a<b and (not result or a>=result[-1][1]),"字幕重叠或倒序")
        result.append((a,b,"\n".join(lines[2:])))
    return result


def intervals(plan,hz,n):
    at=lambda s:round(number(s)*hz)
    prev=0
    require(isinstance(plan,list) and plan,"需提供按顺序排列的区间")
    for row in plan:
        a,b=at(row["start"]),at(row["end"])
        speed=number(row.get("rate",1))
        gap=at(row.get("pause",0))
        kind=row["type"]
        require(kind in ("voice","original"),"区分本人讲述 voice 和保护原声 original")
        require(prev==a<b<=n and gap>=0,"时间表必须无缝覆盖，停顿不能为负")
        require(0<speed<=1.2,"口播倍率必须大于 0 且不能超过 1.20")
        require(kind=="voice" or speed==1,"原声保护区不能变速")
        yield a,b,speed,gap,kind
        prev=b
    require(prev==n,"计划未覆盖母带末尾")


def render(src,srt,plan,out):
    subs=captions(srt)
    with wave.open(str(src),"rb") as f:
        hz,ch,w,n=f.getframerate(),f.getnchannels(),f.getsampwidth(),f.getnframes()
        require(w in (2,3,4) and f.getcomptype()=="NONE","只接收整数 PCM WAV")
        blocks=list(intervals(json.loads(plan.read_text(encoding="utf-8-sig")),hz,n))
        require(subs[-1][1]<=round(n*1000/hz),"字幕超出母带")
        unit=ch*w
        mapping=[]
        chunks=[]
        pos=0
        for a,b,speed,gap,kind in blocks:
            raw=f.readframes(b-a)
            require(len(raw)==(b-a)*unit,"母带截断")
            if speed!=1:
                fmt_audio=f"s{w*8}le"
                filters=[]
                while speed * 2**len(filters) < 0.5:
                    filters.append("atempo=0.5")
                filters.append(f"atempo={speed * 2**len(filters)}")
                raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-f",fmt_audio,
                    "-ar",str(hz),"-ac",str(ch),"-i","pipe:0","-af",",".join(filters),
                    "-f",fmt_audio,"pipe:1"],input=raw)
            count=len(raw)//unit
            require(count>0 and len(raw)%unit==0,"变速区过短或数据不完整")
            mapping.append(dict(type=kind,rate=speed,source=[a,b],output=[pos,pos+count],pause_samples=gap))
            chunks.extend([raw,bytes(unit*gap)])
            pos+=count+gap
    starts=[r["source"][0] for r in mapping]
    def move(ms,left=False):
        sample=min(n,round(ms*hz/1000))
        j=max(0,bisect.bisect_right(starts,sample-int(left))-1)
        entry=mapping[j]
        a,b=entry["source"]
        c,d=entry["output"]
        return round((c+(sample-a)*(d-c)/(b-a))*1000/hz)
    lines=[]
    for i,(a,b,t) in enumerate(subs,1):
        lo,hi=move(a),move(b,True)
        require(lo<hi,"变速后字幕过短")
        require(not any(r["pause_samples"] and a*hz<r["source"][1]*1000<b*hz for r in mapping),
                "插入停顿前请在停顿处断开字幕")
        lines.append(f"{i}\n{fmt(lo)} --> {fmt(hi)}\n{t}\n\n")
    out.mkdir(parents=True,exist_ok=False)
    with wave.open(str(out/"剪辑参考.wav"),"wb") as f:
        f.setparams((ch,w,hz,0,"NONE",""))
        for data in chunks:
            f.writeframesraw(data)
    (out/"剪辑参考.srt").write_text("".join(lines))
    record=dict(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),sample_rate=hz,
                duration=pos/hz,unit="samples",intervals=mapping)
    (out/"时间映射.json").write_text(json.dumps(record,indent=2))
    return dict(seconds=pos/hz,subtitles=len(lines),out=str(out))


def check_bridge(name, bridge, duration):
    """Check the measured extent of one planned sound across a picture cut.

    The endpoints do not establish continuous signal, a natural decay, or
    audibility in a mix. An event that deliberately stops at a cut omits this.
    """
    require(isinstance(bridge, dict) and "cut" in bridge and "span" in bridge,
            f"{name} 跨镜声需要画面切点 cut 和实测声段 span")
    cut=number(bridge["cut"])
    lead=number(bridge.get("lead",0))
    tail=number(bridge.get("tail",0))
    require(0<cut<duration and 0<=lead<=cut+1e-9 and 0<=tail<=duration-cut+1e-9,
            f"{name} 切点或计划的跨镜时长越界")
    label=f"{name}（画切 {cut:.3f} 秒）"
    span=bridge["span"]
    if span is None:
        return [label+" 缺少有效声段，需复听核对"]
    require(isinstance(span,list) and len(span)==2,f"{name} 声段须为起止秒数")
    start,end=map(number,span)
    require(0<=start<end<=duration,f"{name} 实测声段越界或倒序")
    if start>=cut:
        return [label+" 画切前未测到预入"]
    if end<=cut:
        return [label+" 画切后未测到延续"]
    warnings=[]
    if cut-start+1e-9<lead:
        warnings.append(f"{label} 预入比计划少 {lead-(cut-start):.3f} 秒")
    if end-cut+1e-9<tail:
        warnings.append(f"{label} 延续比计划少 {tail-(end-cut):.3f} 秒")
    return warnings


def check(data):
    """Probe exported timing without inferring visual or audio quality."""
    warnings=[]
    fps=number(data["fps"])
    duration=number(data["duration"])
    require(fps>0 and duration>0,"帧率与时长必须为正")
    for item in data["events"]:
        name=item["id"]
        a,b=map(number,item["window"])
        require(0<=a<b<=duration,f"{name} 区间越界")
        if "bezier" in item:
            x1,y1,x2,y2=map(number,item["bezier"])
            require(0<=x1<=1 and 0<=x2<=1,f"{name} 缓动时间控制点超界")
            if not (0<=y1<=y2<=1):
                warnings.append(name+" 检查回摆或过冲是否有意")
        if "anchor" in item:
            want,actual=map(number,item["anchor"])
            require(0<=want<=duration and 0<=actual<=duration,f"{name} 落点越界")
            tol=number(item.get("tolerance_frames",1))
            require(tol>=0,"落点容差不能为负")
            if abs(actual-want)*fps>tol+1e-6:
                warnings.append(f"{name} 相对计划偏移 {(actual-want)*fps:+.2f} 帧")
        if "read" in item:
            start,end,minimum=map(number,item["read"])
            require(a<=start<=end<=b and minimum>=0,f"{name} 阅读区越界")
            if end-start+1e-6<minimum:
                warnings.append(name+" 稳定留读低于本镜目标")
        if "join" in item:
            before,after,limit=map(number,item["join"])
            require(limit>=0,"接点容差不能为负")
            if abs(after-before)>limit:
                warnings.append(name+" 接点差值超过约定")
        if "bridge" in item:
            warnings.extend(check_bridge(name,item["bridge"],duration))
    return dict(events=len(data["events"]),warnings=warnings)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    subs=p.add_subparsers(dest="action",required=True)
    edit=subs.add_parser("render")
    for key in ["src","srt","plan","out"]:
        edit.add_argument(key,type=Path)
    subs.add_parser("check").add_argument("data",type=Path)
    args=p.parse_args()
    try:
        info=render(args.src,args.srt,args.plan,args.out) if args.action=="render" else check(json.loads(args.data.read_text(encoding="utf-8-sig")))
        print(json.dumps(info,ensure_ascii=False))
    except (ValueError,OSError,KeyError,TypeError,wave.Error,subprocess.CalledProcessError) as exc:
        p.error(str(exc))
