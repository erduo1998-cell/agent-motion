"""交接已通过逐场复核和同版全片审片的 MP4。制作导演和收件方使用同一入口。"""
import argparse
import errno
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
from bilingual_captions import audio_codec
from check_action_review import review_files, snapshot, verify
from narration_clock import digest
from scene_plan import production_field, visual_spec_version
from stage_handoff import release_guard


def deliver(episode, video):
    episode, video = episode.resolve(), video.resolve(strict=True)
    if not video.is_relative_to(episode) or video.suffix.lower() != '.mp4':
        raise ValueError('请选择当集的完整 MP4')
    folder = episode / 'review/action-checks'
    files = review_files(folder)
    if not files or not files[-1].with_suffix('.json').is_file():
        raise ValueError('最新一轮尚无封存的动作审片结论，导演须收齐逐项复看')
    with release_guard(episode, video) as stage_receipt:
        return _publish(episode, video, folder, files, stage_receipt)


def _publish(episode, video, folder, files, stage_receipt):
    if visual_spec_version(episode) < 4:
        raise ValueError('新交全片须按现行分场、落幅和现场辨认要求复核')

    record = files[-1]
    seal = record.with_suffix('.json')
    seal_hash = digest(seal)
    record_hash = digest(record)
    production = episode / 'PRODUCTION.md'
    production_hash = digest(production)
    plan = episode / 'shotlist.md'
    srt = episode / production_field(plan.read_text(encoding='utf-8-sig'), '完整 SRT', filename=plan.name)
    preflight = 'clean' in stage_receipt['outputs']
    if preflight:
        # The chain revalidates the bytes of both independent reviews. The
        # creative worksheet was completed against the clean camera rehearsal.
        creative = json.loads(seal.read_bytes())
        preview_hash = creative['versions']['video']
        versions = dict(creative['versions'], video=digest(video))
        count = len(creative['rows'])
    else:
        versions, tasks = snapshot(episode, video)
        count = verify(record, files, versions, tasks, require_sealed=True)
        camera = Path(__file__).with_name('check_camera_handoff.py')
        subprocess.run([sys.executable, str(camera), str(episode), '--scene-review'], check=True,
                       stdout=subprocess.DEVNULL)
    audio_codec(video)

    if stage_receipt['files'][stage_receipt['outputs']['video']] != versions['video']:
        raise ValueError('合装审查通过的影片与本次交接不一致')
    receipt = {'stage_receipt': stage_receipt['receipt'], 'versions': versions, 'review': str(record.relative_to(episode)),
               'review_sha256': record_hash, 'seal_sha256': seal_hash, 'observations': count}
    if preflight:
        final_report = stage_receipt['report']
        receipt.update(preview_sha256=preview_hash, camera_receipt=stage_receipt['parents']['camera'],
                       final_review=final_report, final_review_sha256=stage_receipt['review_files'][final_report])
    else:
        receipt['camera_check'] = 'check_camera_handoff.py --scene-review'
    directory = episode / 'delivery'
    directory.mkdir(exist_ok=True)
    dest = directory / f"{record.stem}-{versions['video']}-{stage_receipt['receipt']}"
    with TemporaryDirectory(dir=directory) as temp:
        staged = Path(temp) / 'cut'
        staged.mkdir()
        if not dest.exists():
            shutil.copyfile(video, staged / 'film.mp4')
            if digest(staged / 'film.mp4') != versions['video']:
                raise ValueError('交接期间导出已变化，须复看新版')
            (staged / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n',
                                                 encoding='utf-8')
        inputs = {record: record_hash, seal: seal_hash, production: production_hash, plan: versions['plan'],
                  episode / 'SCOPE.md': versions['scope'], srt: versions['srt']}
        if review_files(folder) != files or any(digest(path) != expected for path, expected in inputs.items()):
            raise ValueError('交接期间审片轮次、结论或制作文件已变化，请按最新版复核')
        if (staged / 'film.mp4').exists():
            try:
                staged.rename(dest)
            except OSError as exc:
                if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
                # A simultaneous handoff produced this revision. Check its actual contents below.
            else:
                return dest / 'film.mp4'
    if json.loads((dest / 'receipt.json').read_bytes()) != receipt or digest(dest / 'film.mp4') != versions['video']:
        raise ValueError('交付目录中的影片或回执与本次复核不一致')
    return dest / 'film.mp4'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('episode', type=Path)
    parser.add_argument('--video', type=Path, required=True, help='本集拟交全片或收到的已审全片')
    args = parser.parse_args()
    try:
        print(deliver(args.episode, args.video))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'全片未交付：{exc}\n')


if __name__ == '__main__':
    main()
