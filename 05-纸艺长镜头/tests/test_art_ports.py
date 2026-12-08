"""Exercise all three intake paths without creating any live AI images."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL=Path(__file__).resolve().parents[1]/'skills/paperstage'
sys.path.insert(0,str(SKILL/'scripts'))
import accept_art
import art_handoff


def write_json(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')


class ImageSourceTests(unittest.TestCase):
    def test_native_browser_and_user_originals_share_the_same_export_gate(self):
        jobs={
            'object':[{'station':1,'slot':'subject','motif':'话筒'}],
            'landmark':[{'station':2,'slot':'far','motif':'路标'}],
            'metric':[{'station':3,'slot':'metric','copy':['−14%'],
                       'metric':{'value':-14},'artDirection':'完整印面'}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'episode'
            returned=Path(tmp)/'returned'
            for path in (root/'direction',root/'art',returned): path.mkdir(parents=True)
            board={'format':'paperstage-5.3'}
            write_json(root/'direction/board.json',board)
            write_json(root/'direction/art-brief.json',jobs)
            original=SKILL/'references/examples/microphone.png'
            style=SKILL/accept_art.BRIEF['reference']
            files={}
            for i,asset in enumerate(jobs):
                file=returned/f'{asset}.png'
                # Different valid PNG files, so duplicate-content checks still run.
                if asset=='object': shutil.copyfile(original,file)
                elif asset=='landmark': shutil.copyfile(SKILL/'references/examples/asset-sheet.png',file)
                else: shutil.copyfile(style,file)
                files[asset]=file
            with patch.object(accept_art,'art_assignments',return_value=jobs), patch.object(art_handoff,'art_assignments',return_value=jobs):
                accept_art.accept(root,'object',files['object'],'native-return','object.png','话筒',
                                  style_reference=style,provider='Host raster image generator')
                with self.assertRaisesRegex(ValueError,'来源|项目|页面'):
                    accept_art.accept(root,'landmark',files['landmark'],'browser-download','landmark.png','路标',
                                      style_reference=style,page_url='https://flow.google.com/')
                accept_art.accept(root,'landmark',files['landmark'],'browser-download','landmark.png','路标',
                                  style_reference=style,page_url='https://example.org/create/example',provider='Example')
                art_handoff.export(root)
                packet=root/'art-request'
                self.assertEqual([row['asset'] for row in accept_art.read_json(packet/'requests.json')],['metric'])
                self.assertIn('−14%',(packet/'prompts/metric.txt').read_text(encoding='utf-8'))
                art_handoff.collect(root,returned,None)
                shutil.rmtree(returned)
                accept_art.verify_art(root,board,require_origin=True)
                receipt=root/'direction/art-receipts/metric.json'
                rec=accept_art.read_json(receipt)
                finished=root/'art/metric.png'
                shutil.copyfile(SKILL/'references/examples/opening-layout-approved.png',finished)
                with patch.object(accept_art,'derive',side_effect=AssertionError('export must keep edits')):
                    accept_art.verify_art(root,board,require_origin=True)
                shutil.copyfile(root/'art/object.png',finished)
                with self.assertRaisesRegex(ValueError,'相同的成图'):
                    accept_art.verify_art(root,board,require_origin=True)
                shutil.copyfile(SKILL/'references/examples/opening-layout-approved.png',finished)
                self.assertEqual(rec['promptKind'],'requested')
                self.assertEqual(rec['styleReference']['kind'],'requested-image-input')
                (root/'direction/generated'/rec['original']).write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'原图缺失或已变化'):
                    accept_art.verify_art(root,board,require_origin=True)


if __name__=='__main__':
    unittest.main()
