"""Verify an explicitly reviewed tree. Export only the verified bytes."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'release.config.json'
TEXT = {'.tsv','.c','.md','.txt','.json','.py','.mjs','.js','.rs','.ts','.html','.css','.srt','.yaml','.yml','.toml','.svg','.sh','.mdc','.bat','.command'}
PRIVATE = re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----|(?<![\w-])(?:sk-(?:proj-|ant-)?[\w-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[\w]{30,}|AKIA[A-Z0-9]{16})(?![\w-])')
ABS_HOME = re.compile(rb'/(?:Users|home)/[^$<{\s/\\]+/|[A-Za-z]:\\+Users\\+[^<\s\\]+\\+')
DENIED = {'.git','.env','.runtime','.venv','node_modules','__pycache__','work','secrets','credentials','delivery-manifest.json','.DS_Store'}
def digest(data):
    return hashlib.sha256(data).hexdigest()

def load_bytes(name):
    path = PurePosixPath(name)
    if (not path.parts or path.is_absolute() or path.as_posix() != name or '\\' in name
            or any(p in DENIED or p in ('.','..') or p.startswith('.env.') for p in path.parts)):
        raise ValueError('Unsafe release path: ' + name)
    target = ROOT
    for part in path.parts:
        target = target / part
        if target.is_symlink():
            raise ValueError('Symbolic link in release input: ' + name)
    if not target.is_file():
        raise ValueError('Missing release input: ' + name)
    data = target.read_bytes()
    if path.suffix in TEXT and (PRIVATE.search(data) or ABS_HOME.search(data)):
        raise ValueError('Private content signature: ' + name)
    return data

def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--output',type=Path,help='new ZIP destination')
    args=parser.parse_args()
    manifest_bytes = load_bytes(MANIFEST)
    config = json.loads(manifest_bytes)
    entries = config['files']
    listed = [row['path'] for row in entries]
    if not listed or listed != sorted(set(listed)) or MANIFEST in listed:
        raise ValueError('File list must be unique, sorted and exclude the manifest itself.')
    def verified_entries():
        for row in entries:
            name = row['path']
            data = load_bytes(name)
            if digest(data) != row['sha256']:
                raise ValueError('File differs from reviewed version: ' + name)
            yield name,data
        yield MANIFEST,manifest_bytes
    if args.check:
        for _ in verified_entries():
            pass
        print(f'OK: {len(entries)+1} reviewed files')
        return
    filename = args.output or (ROOT/'dist'/('agent-motion-'+config['version']+'.zip'))
    filename.parent.mkdir(parents=True,exist_ok=True)
    if filename.exists():
        raise ValueError('Output already exists. Choose another --output.')
    with tempfile.NamedTemporaryFile(dir=filename.parent,delete=False) as temp:
        staging=Path(temp.name)
    try:
        with zipfile.ZipFile(staging,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as bundle:
            for name,data in verified_entries():
                info=zipfile.ZipInfo('agent-motion/'+name,date_time=(2026,1,1,0,0,0))
                info.create_system=3
                info.external_attr=(0o100755 if name=='start.command' else 0o100644)<<16
                info.compress_type=zipfile.ZIP_DEFLATED
                bundle.writestr(info,data)
        os.link(staging,filename)
    finally:
        staging.unlink(missing_ok=True)
    print(f'{filename}  SHA256 {digest(filename.read_bytes())}')

if __name__ == '__main__':
    try:
        run()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
