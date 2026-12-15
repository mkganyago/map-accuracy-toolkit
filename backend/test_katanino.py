"""Fixed independent integer-fraction oracles, not expected values from the engine."""
import csv,json,math,unittest
from pathlib import Path
from scipy.stats import binomtest
import engine
ROOT=Path(__file__).resolve().parents[1]
BENCH=json.loads((ROOT/'examples/katanino/benchmark.json').read_text())
class KataninoTests(unittest.TestCase):
 def test_independent_metric_oracles(self):
  b=BENCH; records=list(csv.DictReader((ROOT/'examples/katanino/paired_samples.csv').read_text().splitlines()))
  imported=engine.load(engine.Import(text=(ROOT/'examples/katanino/paired_samples.csv').read_text(),kind='pairs'))
  self.assertEqual(imported['matrix'],b['matrix']);self.assertEqual(len(records),190)
  r=engine.compute(engine.Data(names=b['names'],matrix=b['matrix']))
  for key,(a,d) in b['overall_fractions'].items():
   actual=1-r['overall']['Overall accuracy'] if key=='Disagreement' else r['overall'][key]
   self.assertAlmostEqual(actual,a/d,places=12,msg=key)
  for key,items in b['class_fractions'].items():
   for value,(a,d) in zip(r['class_metrics'][key],items):self.assertAlmostEqual(value,a/d,places=12,msg=key)
  expression=b['overall_expressions']['MCC'];self.assertAlmostEqual(r['overall']['MCC'],expression['numerator']/math.sqrt(expression['denominator_sqrt']),places=12)
  transposed=engine.compute(engine.Data(names=b['names'],matrix=[[88,18],[1,83]]))
  for key,target in [('User accuracy','Producer accuracy'),('Producer accuracy','User accuracy')]:
   for x,y in zip(transposed['class_metrics'][key],r['class_metrics'][target]):self.assertAlmostEqual(x,y,places=12)
 def test_wilson_against_independent_scipy(self):
  for n in [1,2,5,10,30,190]:
   for k in range(n+1):
    expected=binomtest(k,n).proportion_ci(confidence_level=.95,method='wilson')
    actual=engine.wilson(k/n,n)
    self.assertAlmostEqual(actual[0],expected.low,places=11);self.assertAlmostEqual(actual[1],expected.high,places=11)
if __name__=='__main__':unittest.main()
