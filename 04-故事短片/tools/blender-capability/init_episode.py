"""Start a story beside its workflow, keeping the local handbook links usable."""
import argparse
import os
from pathlib import Path
import re

WORKFLOW = Path(__file__).resolve().parents[2]
DOCUMENTS = {'production.md': 'PRODUCTION.md', 'scene-scope.md': 'SCOPE.md', 'shotlist.md': 'shotlist.md'}
LINK = re.compile(r'(\]\()([^\s)#]+)(#[^\s)]*)?(\))')


def initialize(episode, workflow=WORKFLOW):
    templates = workflow / 'templates'
    (episode / 'writing/v1').mkdir(parents=True, exist_ok=True)
    for name, output in DOCUMENTS.items():
        def relocate(match):
            href = match[2]
            if '://' in href:
                return match[0]
            target = (templates / href).resolve()
            if target.parent == templates.resolve() and target.name in DOCUMENTS:
                target = episode / DOCUMENTS[target.name]
            relative = Path(os.path.relpath(target, episode)).as_posix()
            return f'{match[1]}{relative}{match[3] or ""}{match[4]}'
        text = LINK.sub(relocate, (templates / name).read_text(encoding='utf-8'))
        try:
            with (episode / output).open('x', encoding='utf-8') as handle:
                handle.write(text)
        except FileExistsError:
            pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='从公开模板建本集工作文件，再次运行保留已有填写。')
    parser.add_argument('episode', type=Path)
    initialize(parser.parse_args().episode.resolve())
