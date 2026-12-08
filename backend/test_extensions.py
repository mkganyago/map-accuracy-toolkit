import unittest,io
import numpy as np
from PIL import Image
import assessment,toc
from test_toc import example
class ExtensionTests(unittest.TestCase):
 def test_original_strata_and_intervals(self):
  records=[dict(map_class='A',ref_class='A',stratum='wet'),dict(map_class='B',ref_class='A',stratum='wet'),dict(map_class='A',ref_class='B',stratum='dry'),dict(map_class='B',ref_class='B',stratum='dry')]
  d=assessment.RecordInput(names=['A','B'],matrix=[[1,1],[1,1]],records=records,populations={'wet':20,'dry':80},reps=200)
  r=assessment.compute(d);np.testing.assert_allclose(r['matrix'],[[.1,.4],[.1,.4]]);self.assertAlmostEqual(r['overall']['Overall accuracy'],.5);self.assertAlmostEqual(r['class_metrics']['User accuracy'][0],.2);self.assertAlmostEqual(r['class_metrics']['Producer accuracy'][0],.5);self.assertIn('F1',r['class_ci']);self.assertEqual(r,assessment.compute(d))
  image=Image.open(io.BytesIO(assessment.plot(assessment.RecordPlot(**d.model_dump(),chart='accuracy')).body));self.assertEqual(image.size,(2100,1500))
  with self.assertRaises(Exception):assessment.compute(assessment.RecordInput(**{**d.model_dump(),'populations':{'wet':20,'dry':80,'unsampled':10}}))
  with self.assertRaises(Exception):assessment.compute(assessment.RecordInput(**{**d.model_dump(),'matrix':[[2,1],[1,1]]}))
 def test_toc_bootstrap(self):
  d=toc.TOCInput(**example(),bootstrap_reps=200,seed=42);r=toc.compute_toc(d);self.assertEqual(r,toc.compute_toc(d));c=r['curves'][0];self.assertEqual(len(c['band']['diagnosed_fraction']),101);self.assertLessEqual(c['auc_ci'][0],c['auc_ci'][1]);self.assertTrue(all(a<=b for a,b in zip(c['band']['lower_hits_fraction'],c['band']['upper_hits_fraction'])));self.assertAlmostEqual(c['auc'],.8645833333333333)
  image=Image.open(io.BytesIO(toc.plot_toc(toc.TOCPlot(**d.model_dump())).body));self.assertEqual(image.size,(2100,2100))
 def test_blocks_and_census(self):
  text='reference,score,stratum,block\n1,4,A,1\n0,3,A,1\n1,2,A,2\n0,1,A,2'
  r=toc.compute_toc(toc.TOCInput(text=text,curves=[{'column':'score'}],block_column='block',bootstrap_reps=200));self.assertIn('spatial-block',r['bootstrap']['method'])
  with self.assertRaises(Exception):toc.compute_toc(toc.TOCInput(text=text,curves=[{'column':'score'}],design='census',bootstrap_reps=200))
if __name__=='__main__':unittest.main()
