import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import seedance_longform as lf
from seedance_prompt_rules import rules

class LongformTests(unittest.TestCase):
 def test_all_durations(self):
  for n in range(4,241):
   ds=lf.segment_lengths(n)
   self.assertEqual(sum(ds),n);self.assertTrue(all(4<=d<=15 for d in ds))
  self.assertEqual(lf.segment_lengths(240),[15]*16)
  for bad in [True,3,241,15.2]:
   with self.assertRaises(ValueError):lf.segment_lengths(bad)
 def test_global_timeline_and_rules(self):
  part={'duration':8,'background':'kitchen','hook':'产品演示','rationale':'产品实测','shots':[{'start':0,'end':8,'visual':'Show original scissors from <Picture 1>.','voiceover':'剪刀握着顺手'}]}
  master={'segments':[copy.deepcopy(part),copy.deepcopy(part)]}
  lf.validate_master(master,{'豆包长片总秒':16,'图片':['product.png']})
  flat=lf.flatten(master);self.assertEqual(flat['shots'][1]['start'],8)
  master['segments'][1]['shots'][0]['visual']='Show <Picture 3>'
  with self.assertRaises(ValueError):lf.validate_master(master,{'豆包长片总秒':16,'图片':['product.png']})
  text=rules({'视频类型':'达人开箱视频','指定秒数':15},1,3)
  self.assertIn('包装',text);self.assertIn('不是最后一段',text)
 def test_resume_does_not_resubmit(self):
  import creative_versions as cv
  part={'duration':15,'background':'kitchen','hook':'产品演示','rationale':'产品实测','shots':[{'start':0,'end':7,'visual':'Show scissors from <Picture 1>.','voiceover':'剪刀握着顺手'},{'start':7,'end':15,'visual':'Show original scissors.','voiceover':'剪刀剪得利落'}]}
  with tempfile.TemporaryDirectory() as td:
   b=Path(td);(b/'H3参考包').mkdir()
   job={'豆包长片总秒':30,'图片':['product.png'],'产品':'厨房剪刀','root':td,'identity':'test','无音频模式':True,'视频类型':'功能演示'}
   cv.save(b/'创作任务.json',job);cv.save(b/'整片策划.json',{'segments':[part,part]})
   (b/'固定产品动作基线.txt').write_text('subject_definitions: <Picture 1> scissors.\nsummary:\nPhysical action rules: cut once.\noverall_soundscape:')
   calls=[]
   def submit(child,secret):
    rec=cv.read(child/'RunningHub任务.json',{})
    if rec.get('taskId'):return rec['taskId']
    calls.append(child.name);cv.save(child/'RunningHub任务.json',{'provider':'Doubao','taskId':child.name});return child.name
   def fetch(child,q,secret):
    p=child/'clip.mp4';p.write_bytes(b'fixture');return p
   def tail(src,target):target.write_bytes(b'fixture');return target
   def merge(paths,target,silent):target.parent.mkdir(exist_ok=True);target.write_bytes(b'merged');return target
   with patch('seedance_2.submit',side_effect=submit),patch('seedance_2.query',return_value={'status':'SUCCESS'}),patch('seedance_2.fetch',side_effect=fetch),patch('seedance_2.extract_tail_frame',side_effect=tail),patch('studio.probe',return_value=(15,None)),patch('seedance_longform.merge',side_effect=merge),patch('delivery.export_clip'):
    states=[];state=lambda x,**kw:states.append(x)
    lf.run(b,'test',state,b/'cancel')
    self.assertEqual(len(calls),2)
    lf.run(b,'test',state,b/'cancel')
    self.assertEqual(len(calls),2);self.assertEqual(states[-1],'已下载')
    self.assertTrue((b/'分段视频/第01段/clip.mp4').exists())
    # A failed task may only be resubmitted via the explicit verified retry action.
    with patch('seedance_2.query',return_value={'status':'running'}):
     with self.assertRaises(ValueError):lf.retry_failed_segment(b,'test')
    self.assertTrue((b/'分段视频/第02段/RunningHub任务.json').exists())

if __name__=='__main__':unittest.main()
