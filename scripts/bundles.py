"""Build or verify the six independent downloads from the reviewed source list."""
import argparse
import hashlib
import io
import json
import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import quote, unquote

from release import ROOT, MANIFEST, load_bytes, digest

OUT = ROOT / "downloads"
URL = 'https://github.com/erduo1998-cell/agent-motion/blob/main/'
COMMON = ('LICENSE', 'NOTICE', 'THIRD_PARTY_NOTICES.md')
TALK = ('package.json', 'package-lock.json', 'serve.mjs', 'tests/fixtures/smoke.html',
        'tests/fixtures/render-window.srt', 'scripts/rvm-model.json', 'scripts/requirements-matting.txt',
        *('scripts/' + x + '.mjs' for x in ('browser','bootstrap','doctor','download','install-media',
                                             'matte','matting-smoke','media-tools','runtime','setup','smoke','read-stage')),
        'scripts/matte.py')
STEM = '01-拆片建库/skills/am-sound-template/'


def specialized(files, flow):
    folder = flow['directory']
    key = flow['id']
    package = {name: data for name, data in files.items() if name.startswith((folder + '/', 'workflows/' + key + '/'))}
    package['scripts/workflows.mjs'] = files['scripts/workflows.mjs']
    single = dict(flow)
    for k in ('sample', 'gallery'):
        if flow[k].split('#')[0] not in package:
            single[k] = URL + quote(flow[k],safe='/#')
    package['workflows/catalog.json'] = (json.dumps({'version': 2, 'workflows': [single]},
                                                    ensure_ascii=False, indent=2) + '\n').encode()
    if key == 'talk-motion':
        package.update({n: files[n] for n in TALK})
        for name, data in files.items():
            if name.startswith(('.agents/skills/motion-craft/references/', '.agents/skills/srt-reference-to-three/references/')):
                package[name] = data
            if name.startswith((STEM + 'scripts/', STEM + 'references/')):
                package['shared/sound/' + name[len(STEM):]] = data
        pkg = json.loads(files['package.json'])
        pkg['scripts'] = {k:v for k,v in pkg['scripts'].items() if k in
                          ('onboard:talk','doctor','setup:talk','matte','matting:smoke','smoke','workflows')}
        package['package.json'] = (json.dumps(pkg, indent=2) + '\n').encode()
    title = flow['name']
    guide = (f"# {title}\n\n{flow['beforeStart']}\n\n"
             f"打开 [{title}说明]({folder}/README.md)，按[本流程规则]({folder}/AGENTS.md)接件。"
             "独立包只启用这一套岗位。跨项目协作先确定镜号、时段、原声版本和交件范围。\n\n"
             f"> {flow['prompt']}\n")
    package['AGENTS.md'] = package['README.md'] = guide.encode()
    for role in flow['skills']:
        skill = role['id']
        rel = f'{folder}/skills/{skill}/SKILL.md'
        desc = re.search('^description: (.+)$', package[rel].decode(), re.M)[1]
        package[f'.agents/skills/{skill}/SKILL.md'] = (
            f'---\nname: {skill}\ndescription: {desc}\n---\n\n读取[本流程岗位](../../../{rel})'
            f'并按[流程规则](../../../{folder}/AGENTS.md)接件。\n').encode()
    # The source tree keeps cross-workflow links. A single download must never pull sibling code.
    for name, data in list(package.items()):
        if not name.endswith('.md'):
            continue
        body = data.decode()
        if key == 'talk-motion':
            body = body.replace('../../../' + STEM, '../../../shared/sound/')
        def local_or_online(match):
            ref = match[1]
            if ref.startswith(('#','http:', 'https:', 'mailto:')):
                return match[0]
            href, sep, anchor = ref.partition('#')
            dest = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(href)))
            if dest in package or dest in COMMON or any(n.startswith(dest+'/') for n in package):
                return match[0]
            return '](' + URL + quote(dest) + sep + anchor + ')'
        package[name] = re.sub(r'\]\(([^)\s]+)\)', local_or_online, body).encode()
    return package


def inputs():
    manifest = json.loads(load_bytes(MANIFEST))
    files = {}
    for row in manifest['files']:
        name = row['path']
        if name.startswith('downloads/') or name == 'install.py':
            continue
        data = load_bytes(name)
        if digest(data) != row['sha256']:
            raise ValueError('Review source before packaging: ' + name)
        files[name] = data
    catalog = json.loads(files['workflows/catalog.json'])
    studio = {n[7:]:b for n,b in files.items() if n.startswith('Studio/')}
    if not {'启动.py','AGENTS.md','首次使用.md','流程/导演.md','测试/试做.py'} <= studio.keys():
        raise ValueError('Incomplete Studio source list')
    common = {n:files[n] for n in COMMON}
    # Notices cover the whole repository. Point to provenance without shipping the other projects.
    notice = common['THIRD_PARTY_NOTICES.md'].decode()
    common['THIRD_PARTY_NOTICES.md'] = re.sub(r'\]\(((?:examples/|05-)[^)]*)\)',
        lambda m: '](' + URL + quote(m[1]) + ')', notice).encode()
    yield 'studio', studio | common
    for flow in catalog['workflows']:
        yield flow['id'], specialized(files, flow) | common


def build(key, package):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as z:
        for name, data in sorted(package.items()):
            info = zipfile.ZipInfo(key + '/' + name, (2026,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--build',action='store_true')
    args = parser.parse_args()
    verify_installer(args.build)


def verify_installer(rebuild=False):
    if rebuild:
        OUT.mkdir(exist_ok=True)
    checksums = {}
    for key, package in inputs():
        path = OUT/(key+'.zip')
        if rebuild:
            path.write_bytes(build(key, package))
        payload = path.read_bytes()
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            if sorted(z.namelist()) != sorted(key+'/'+n for n in package):
                raise ValueError('Unexpected package files: ' + key)
            for name, data in package.items():
                if z.read(key+'/'+name) != data:
                    raise ValueError('Package mismatch: ' + name)
        checksums[key] = hashlib.sha256(payload).hexdigest()
        print(f'{key}: {len(package)} files / {len(payload)} bytes')
    script = (ROOT/'install.py').read_text(encoding='utf-8')
    new = re.sub(r'^SHA256 = \{(?:\}|\n.*?^\})', 'SHA256 = '+json.dumps(checksums,indent=4), script,
                 count=1, flags=re.M|re.S)
    if 'SHA256 = '+json.dumps(checksums,indent=4) not in new:
        raise ValueError('Missing checksum block in the installer')
    if script != new:
        if not rebuild:
            raise ValueError('Installer checksums differ from packages')
        (ROOT/'install.py').write_text(new,encoding='utf-8',newline='\n')


if __name__ == '__main__':
    run()
