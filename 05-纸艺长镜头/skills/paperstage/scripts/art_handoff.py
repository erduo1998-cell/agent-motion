"""Export an image brief for any provider, then register the user's originals."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from accept_art import BRIEF, IMAGE_EXTENSIONS, MANUAL_TOOL, SKILL, accept, read_json
from editorial import art_assignments


def prompt_for(entries):
    blocks=[BRIEF['instructions']]
    for job in entries:
        lines=[f"站号 {job['station']}，构件用途 {job['slot']}。"]
        for key,label in (('motif','题材'),('view','承印与机位'),('action','镜内动作'),
                          ('artDirection','纸面设计'),('dataArt','主体设计')):
            if job.get(key): lines.append(f'{label}：{job[key]}')
        if job.get('sharedView'):
            lines.append('与主体共用机位：'+json.dumps(job['sharedView'],ensure_ascii=False))
        if job.get('copy'):
            lines.append('以下文字逐项原样印在同一张图上：\n'+'\n'.join(job['copy']))
            lines.append('读数与关系：'+json.dumps(job['metric'],ensure_ascii=False))
        blocks.append('\n'.join(lines))
    return '\n\n'.join(blocks)+'\n'


def pending(root):
    board=read_json(root/'direction/board.json')
    assigned=art_assignments(board)
    prepared=read_json(root/'direction/art-brief.json')
    for asset,jobs in assigned.items():
        if jobs[0]['slot']=='overview-photo' or (root/'direction/art-receipts'/f'{asset}.json').is_file():
            continue
        # The normal builder also records the planned camera for the same jobs.
        yield asset,prepared[asset]


def export(root):
    target=root/'art-request'
    if target.exists():
        raise ValueError('已有 art-request，请沿用该交接清单')
    jobs=dict(pending(root))
    if not jobs: raise ValueError('本期生成件已登记齐全')
    (target/'prompts').mkdir(parents=True)
    style=Path(BRIEF['reference']).name
    shutil.copyfile(SKILL/BRIEF['reference'],target/style)
    items=[]
    for asset,entries in jobs.items():
        path=target/'prompts'/f'{asset}.txt'
        path.write_text(prompt_for(entries),encoding='utf-8')
        items.append(dict(asset=asset,prompt=path.relative_to(target).as_posix(),
                          reference=style,returnName=asset+'.png',slot=entries[0]['slot']))
    (target/'requests.json').write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (target/'README.md').write_text(
        '# Paperstage 生图交件\n\n'
        '打开 requests.json，逐件使用 prompts 下的提示词，把 paperstage-style.png 添加为图像参考。'
        '按 returnName 的素材 ID 保存真实下载原件，可以用 PNG、JPEG 或 WebP。\n'
        '每个素材 ID 交一个文件，避免使用预览小图。读数牌逐字核对数字、符号和单位。'
        '将这些原图放在同一个文件夹，交回给制作 Agent。\n',encoding='utf-8')
    print(f'{target} · {len(items)} 件待生图')


def collect(root,folder,provider):
    target=root/'art-request'
    if not folder.is_dir(): raise ValueError('交回图片应放在一个目录内')
    jobs=dict(pending(root))
    found={}
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.stem in jobs and path.suffix.lower().lstrip('.') in IMAGE_EXTENSIONS:
            if path.stem in found: raise ValueError('每个素材 ID 请只交一份原图：'+path.stem)
            found[path.stem]=path
    if not found and jobs:
        raise ValueError('未找到待交的图片，文件名应使用 requests.json 里给出的素材 ID')
    for asset,source in found.items():
        prompt=(target/'prompts'/f'{asset}.txt').read_text(encoding='utf-8')
        reference=target/Path(BRIEF['reference']).name
        accept(root,asset,source,MANUAL_TOOL,source.name,prompt,style_reference=reference,provider=provider)
    print(f'已登记 {len(found)} 件。')
    if missing:=set(jobs)-found.keys(): print('尚缺 '+ '、'.join(sorted(missing)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episode',type=Path,required=True)
    parser.add_argument('--import',dest='source_dir',type=Path,help='directory containing returned original images')
    parser.add_argument('--provider',help='image tool name when supplied by the user')
    args=parser.parse_args()
    try:
        if args.source_dir: collect(args.episode,args.source_dir,args.provider)
        else: export(args.episode)
    except (ValueError,OSError,subprocess.CalledProcessError) as error:
        parser.exit(2,str(error)+'\n')


if __name__=='__main__':
    main()
