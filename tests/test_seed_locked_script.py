import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from seed_locked_script import blueprint,plan
from seedance_prompt_rules import rules,product_rule

class LockedScriptTests(unittest.TestCase):
 def test_product_and_type_matrix(self):
  for product in ['五色削皮刀','厨房剪刀','圆形打孔蒸盘','新产品']:
   for kind in ['功能演示','口播带货','剧情种草','使用教程','细节展示','达人开箱视频']:
    text=rules({'产品':product,'视频类型':kind,'指定秒数':15})
    self.assertIn('当前产品专属边界',text);self.assertIn(kind,text)
  self.assertIn('原孔洞',product_rule({'产品':'五色削皮刀'}))
  self.assertIn('锅沿',product_rule({'产品':'蒸盘'}))
 def test_model_never_owns_dialogue(self):
  text='厨房剪刀握着顺手，剪蔬菜利落，挂起来不占地方。'
  lengths,slots=blueprint(text,35)
  with tempfile.TemporaryDirectory() as td:
   b=Path(td);image=b/'product.png';Image.new('RGB',(30,30),'green').save(image)
   (b/'固定产品动作基线.txt').write_text('subject_definitions: <Picture 1> kitchen scissors. Physical action rules: close once.')
   job={'产品':'厨房剪刀','图片':[str(image)],'视频类型':'功能演示','豆包长片总秒':35,'指定秒数':35,'无音频模式':False}
   with patch('creative_versions.ask',return_value={'background':'bright kitchen','visuals':['Show kitchen scissors steadily.']*len(slots),'voiceover':'模型无权添加这句'}):
    result=plan(b,job,text)
   self.assertEqual(''.join(s['voiceover'] for p in result['segments'] for s in p['shots']),text)
   self.assertEqual(sum(p['duration'] for p in result['segments']),35)

if __name__=='__main__':unittest.main()
