"""Render an editable Paperstage scene using Chromium, a finite shutter and FFmpeg."""
import argparse
import base64
import hashlib
import json
import math
import mimetypes
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

SKILL = Path(__file__).resolve().parents[1]
HOST = 'http://paperstage.localhost'
DRAW = """([time, fps, samples, exposure, format]) => {
    const stage = window.paperStage;
    if (samples > 1 && exposure > 0) stage.renderExposure(time, fps, samples, exposure);
    else stage.render(time);
    const canvas = document.querySelector('canvas');
    return {image:canvas.toDataURL(format, 0.965).split(',')[1], camera:stage.inspect()};
}"""


def serve(page, film, world_version=0):
    roots = {'runtime': SKILL/'runtime', 'film':film}
    blocked = []
    reference = film/'direction'/'master.png'
    reference_size = reference.stat().st_size if world_version in (3, 4, 5, 6) and reference.is_file() else None
    def refuse(route, name):
        blocked.append(name)
        return route.fulfill(status=403, body='The direction image is an authoring reference outside the rendered world.')
    def fulfill(route):
        url = urlsplit(route.request.url)
        scope, _, name = unquote(url.path).lstrip('/').partition('/')
        root = roots.get(scope)
        if url.hostname != 'paperstage.localhost' or root is None:
            return route.abort()
        path = (root/name).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            return route.fulfill(status=404,body='missing resource')
        if scope == 'film' and world_version in (3, 4, 5, 6):
            relative = path.relative_to(root.resolve())
            if relative.parts[0] == 'direction' and relative.as_posix() != 'direction/board.json':
                return refuse(route, name)
            if path.stat().st_size == reference_size and hashlib.sha256(path.read_bytes()).digest() == hashlib.sha256(reference.read_bytes()).digest():
                return refuse(route, name)
        mime = 'text/javascript' if path.suffix in {'.js','.mjs'} else mimetypes.guess_type(path)[0] or 'application/octet-stream'
        route.fulfill(path=path,content_type=mime)
    page.route('**/*',fulfill)
    return blocked


def probe(path):
    result = subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)])
    return json.loads(result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',type=Path)
    parser.add_argument('--audio',type=Path)
    parser.add_argument('--subtitles',type=Path,help='matching SRT to embed as a selectable subtitle track')
    parser.add_argument('--out',type=Path,required=True,help='MP4 or, with --stills, a directory')
    parser.add_argument('--production',action='store_true',help='require a prepared episode, its frozen rig, sources and delivery settings')
    parser.add_argument('--size')
    parser.add_argument('--fps',type=int)
    parser.add_argument('--samples',type=int,default=3,help='temporal samples across one shutter interval')
    parser.add_argument('--shutter',type=float,help='exposure measured as a fraction of one frame')
    parser.add_argument('--stills',help='comma-separated absolute seconds for full shutter stills')
    args=parser.parse_args()
    scene=args.scene.resolve(strict=True)
    board_file = scene.parent/'direction'/'board.json'
    board = json.loads(board_file.read_text(encoding='utf-8')) if board_file.is_file() else {}
    world_version = board.get('schema', 0)
    from prepare import FORMAT, FOLD_FORMAT, BEAT_FORMAT, FIRST_EVIDENCE_FORMAT, verify_instance
    prepared = board.get('format') == FORMAT or (scene.parent/'direction/content.json').is_file()
    if args.production and board.get('format') not in (FORMAT,FOLD_FORMAT,BEAT_FORMAT,FIRST_EVIDENCE_FORMAT):
        parser.error('正式新片须先用 prepare.py 从同版声字与场景清单建片')
    frozen=SKILL/'MANIFEST.sha256'
    if args.production and frozen.is_file():
        from prepare import file_hash
        for row in frozen.read_text(encoding='utf-8').splitlines():
            expected,name=row.split('  ',1)
            if name.startswith(('runtime/','templates/','scripts/')):
                path=SKILL/name
                if not path.is_file() or file_hash(path)!=expected:
                    parser.error(f'安装包中的固定制作文件发生变化：{name}')
    if prepared:
        if scene.name!='scene.mjs':
            parser.error('使用建片程序生成的 scene.mjs 入口')
        args.audio = args.audio or scene.parent/'input/voice.wav'
        args.subtitles = args.subtitles or scene.parent/'input/narration.srt'
        try:
            verify_instance(scene.parent,args.audio,args.subtitles,final=not args.stills or args.production,require_origin=args.production)
        except (ValueError, OSError) as e:
            parser.error(str(e))
    try:
        w,h=map(int,args.size.lower().split('x')) if args.size else (board['size'] if prepared else [1080,1920])
    except ValueError:
        parser.error('--size expects WIDTHxHEIGHT')
    if args.fps is None: args.fps = board['fps'] if prepared else 30
    if args.shutter is None: args.shutter = .6 if prepared else .5
    if min(w,h)<8 or w%2 or h%2 or not 1<=args.fps<=120 or not 1<=args.samples<=24 or not 0<=args.shutter<=1:
        parser.error('Use even dimensions, positive fps/samples and a shutter fraction in [0,1].')
    if prepared and not args.stills and ([w,h]!=board['size'] or args.fps!=board['fps'] or args.samples!=3 or args.shutter!=.6):
        parser.error('正式新片沿用内容清单的画幅、帧率与范片快门')
    if not args.stills and not args.audio:
        parser.error('Provide the matching original voice clip with --audio.')
    if world_version in (3, 4, 5, 6) and not args.stills and (args.samples < 2 or args.shutter <= 0):
        parser.error('Use a multisample shutter for a finished continuous-world film.')
    with sync_playwright() as pw:
        launch={'headless':True,'args':['--enable-gpu','--ignore-gpu-blocklist','--disable-background-timer-throttling']}
        if os.environ.get('PAPERSTAGE_CHROME'):
            browser=pw.chromium.launch(executable_path=os.environ['PAPERSTAGE_CHROME'],**launch)
        else:
            try: browser=pw.chromium.launch(channel='chrome',**launch)
            except Exception: browser=pw.chromium.launch(**launch)
        page=browser.new_page(viewport={'width':w,'height':h},device_scale_factor=1)
        errors=[]
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('console',lambda m: errors.append(m.text) if m.type=='error' and ('shader' in m.text.lower() or 'webgl' in m.text.lower()) else None)
        blocked = serve(page,scene.parent,world_version)
        from urllib.parse import quote
        page.goto(f'{HOST}/runtime/stage.html?scene=/film/{quote(scene.name)}&w={w}&h={h}&fps={args.fps}&world={world_version}',wait_until='load')
        page.wait_for_function("typeof window.paperStageReady !== 'undefined'",timeout=30000)
        page.evaluate('async () => {await window.paperStageReady;}')
        if blocked: raise ValueError(f'Direction references requested by renderer: {blocked}')
        duration=page.evaluate('window.paperStage.duration')
        if not isinstance(duration,(float,int)) or not 0<duration<=60:
            raise ValueError(f'Scene duration must be in (0, 60], got {duration}')
        def capture(t,mime):
            if not 0<=t<=duration: raise ValueError(f'Out of range: {t}')
            value=page.evaluate(DRAW,[t,args.fps,args.samples,args.shutter,mime])
            if blocked: raise ValueError(f'Direction references requested by renderer: {blocked}')
            if errors: raise RuntimeError('\n'.join(errors))
            return base64.b64decode(value['image']),value['camera']
        if args.stills:
            args.out.mkdir(parents=True,exist_ok=True)
            for t in map(float,args.stills.split(',')):
                data,_=capture(t,'image/png')
                (args.out/f'{t:07.3f}.png').write_bytes(data)
            return
        if abs(float(probe(args.audio)['format']['duration'])-duration)>0.002:
            raise ValueError('Scene and supplied audio must cover the same window.')
        count=max(1,math.ceil(duration*args.fps-1e-9))
        args.out.parent.mkdir(parents=True,exist_ok=True)
        track=[]
        with tempfile.TemporaryDirectory(dir=args.out.parent) as build:
            movie=Path(build)/'film.mp4'
            command=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate',str(args.fps),
                     '-c:v','mjpeg','-i','-','-i',str(args.audio)]
            if args.subtitles:
                command.extend(['-f','srt','-i',str(args.subtitles)])
            command.extend(['-map','0:v:0','-map','1:a:0'])
            if args.subtitles:
                command.extend(['-map','2:s:0','-c:s','mov_text','-metadata:s:s:0','language=zho','-disposition:s:0','0'])
            command.extend([
                     '-vf','scale=in_range=full:out_range=limited:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p',
                     '-c:v','libx264','-preset','veryfast','-crf','17','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                     '-c:a','aac','-b:a','160k','-movflags','+faststart',str(movie)])
            with subprocess.Popen(command,stdin=subprocess.PIPE) as proc:
                try:
                    for frame in range(count):
                        t=frame/args.fps
                        buf,meta=capture(t,'image/jpeg')
                        proc.stdin.write(buf)
                        track.append({'frame':frame,'time':round(t,6),**meta})
                        if (frame+1)%90==0: print(f'{frame+1}/{count}',flush=True)
                finally:
                    proc.stdin.close()
                if proc.wait(): raise RuntimeError('FFmpeg failed')
            result=probe(movie)
            video=next(s for s in result['streams'] if s['codec_type']=='video')
            audio=next(s for s in result['streams'] if s['codec_type']=='audio')
            if args.subtitles and not any(s['codec_name']=='mov_text' for s in result['streams']):
                raise RuntimeError('Missing selectable subtitles in encoded media.')
            if int(video['nb_frames'])!=count or (video['width'],video['height'])!=(w,h) or abs(float(audio['duration'])-duration)>1/args.fps:
                raise RuntimeError('Encoded media differs from the requested frame/audio window.')
            audit={'duration':duration,'fps':args.fps,'size':[w,h],'shutter':args.shutter,'samples':args.samples,'frames':track}
            report=Path(build)/'camera.json'
            report.write_text(json.dumps(audit,ensure_ascii=False,separators=(',',':'))+'\n', encoding='utf-8')
            movie.replace(args.out)
            report.replace(args.out.with_suffix('.camera.json'))
            print(f'{args.out}: {count} frames, {duration}s.',flush=True)
        browser.close()


if __name__=='__main__':
    main()
