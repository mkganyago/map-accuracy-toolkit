"""TOC scientific invariants and independent weighted pairwise AUC checks."""
import io
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from fastapi.testclient import TestClient
import toc
from main import app
EXAMPLE=Path(__file__).resolve().parents[1]/'frontend/public/tutorial/toc_pontius_example.csv'
def example():
    return dict(text=EXAMPLE.read_text(),curves=[dict(column='elevation',direction='lower')],design='strat',strata=[dict(name=str(i+1),size=size,rank=i+1) for i,size in enumerate([20,40,40])])
def pairwise_auc(scores,refs,weights,direction):
    # Independent concordance probability, not trapezoid integration.
    wins=total=0.
    for i in range(len(refs)):
        if refs[i]!=1:continue
        for j in range(len(refs)):
            if refs[j]!=0:continue
            a,b=scores[i],scores[j];w=weights[i]*weights[j]
            wins+=w*(.5 if a==b else float(a<b if direction=='lower' else a>b));total+=w
    return wins/total
class TOCTests(unittest.TestCase):
    def test_published_counts_and_independent_auc(self):
        r=toc.compute_toc(toc.TOCInput(**example()))
        self.assertEqual((r['observations'],r['extent'],r['abundance']),(14,100,40))
        self.assertEqual([s['weight'] for s in r['strata']],[10,5,10])
        p=r['curves'][0]['points'][4]
        self.assertEqual([p[k] for k in ('threshold','hits','false_alarms','misses','correct_rejections')],[42,20,10,20,50])
        self.assertEqual(len(r['curves'][0]['points']),10) # nine distinct values plus origin
        _,rows=toc.read_csv(EXAMPLE.read_text());refs=[float(x['reference']) for _,x in rows];weights=[10 if x['stratum']!='2' else 5 for _,x in rows]
        for c,column in [(r['curves'][0],'elevation'),(r['strata_baseline'],'stratum')]:
            expected=pairwise_auc([float(x[column]) for _,x in rows],refs,weights,'lower')
            self.assertAlmostEqual(c['auc'],expected)
        self.assertAlmostEqual(r['curves'][0]['auc'],.8645833333333333)
        self.assertAlmostEqual(r['strata_baseline']['auc'],.625)
        self.assertFalse(r['curves'][0]['quantity_match']['attainable'])
        self.assertAlmostEqual(r['curves'][0]['quantity_match']['hits'],80/3)
    def test_perfect_reversed_and_tied(self):
        for scores,expected in [([4,3,2,1],1),([1,2,3,4],0),([1,1,1,1],.5)]:
            text='reference,score\n'+'\n'.join('%s,%s'%(r,s) for r,s in zip([1,1,0,0],scores))
            r=toc.compute_toc(toc.TOCInput(text=text,curves=[dict(column='score')]))
            self.assertAlmostEqual(r['curves'][0]['auc'],expected)
            if expected==.5:self.assertEqual(len(r['curves'][0]['points']),2)
    def test_random_weighted_auc_invariants_and_reversal(self):
        rng=np.random.default_rng(71)
        for _ in range(30):
            refs=np.r_[0,1,rng.integers(0,2,18)];scores=rng.integers(0,6,20);ids=np.arange(20)%3;sizes=[3,8,17];counts=np.bincount(ids);weights=np.array([sizes[id]/counts[id] for id in ids])
            data=dict(text='reference,score,stratum\n'+'\n'.join('%s,%s,%s'%row for row in zip(refs,scores,ids)),curves=[dict(column='score')],design='strat',strata=[dict(name=str(i),size=size,rank=i+1) for i,size in enumerate(sizes)])
            r=toc.compute_toc(toc.TOCInput(**data));c=r['curves'][0]
            self.assertAlmostEqual(c['auc'],pairwise_auc(scores,refs,weights,'higher'))
            e,p=r['extent'],r['abundance']
            for v in c['points']:
                h,f,m,cr=[v[k] for k in ('hits','false_alarms','misses','correct_rejections')]
                self.assertAlmostEqual(h+f+m+cr,e);self.assertAlmostEqual(h+m,p)
                self.assertAlmostEqual(v['quantity_difference']+v['allocation_difference'],f+m)
                self.assertGreaterEqual(h+1e-10,max(0,v['diagnosed']-(e-p)));self.assertLessEqual(h,min(v['diagnosed'],p)+1e-10)
            data['curves'][0]['direction']='lower'
            reverse=toc.compute_toc(toc.TOCInput(**data))['curves'][0]
            self.assertAlmostEqual(c['auc']+reverse['auc'],1)
    def test_permutation_scale_and_prevalence_over_half(self):
        d=example();r=toc.compute_toc(toc.TOCInput(**d))
        header,*rows=d['text'].splitlines();d['text']='\n'.join([header]+rows[::-1])
        self.assertEqual(r,toc.compute_toc(toc.TOCInput(**d)))
        for s in d['strata']:s['size']*=100
        scaled=toc.compute_toc(toc.TOCInput(**d));self.assertAlmostEqual(r['curves'][0]['auc'],scaled['curves'][0]['auc'])
        high=toc.compute_toc(toc.TOCInput(text='reference,score\n1,4\n1,3\n1,2\n0,1',curves=[dict(column='score')],extent=100))
        self.assertEqual(high['prevalence'],.75);self.assertEqual(high['curves'][0]['auc'],1)
    def test_invalid_data_rejected(self):
        for text in ['reference,score\n1,2,3\n0,4','reference,score\n1,nan\n0,2','reference,score\n1,inf\n0,2','reference,score\n1,\n0,2','reference,score\n2,3\n0,2','reference,score\n1,3\n1,2','reference,reference\n1,3\n0,2']:
            with self.subTest(text=text),self.assertRaises(toc.HTTPException):toc.compute_toc(toc.TOCInput(text=text,curves=[dict(column='score')]))
        for edit in ('missing','extra','zero','duplicate-rank','blank-stratum'):
            d=example()
            if edit=='missing':d['strata'].pop()
            elif edit=='extra':d['strata'].append(dict(name='4',size=2,rank=4))
            elif edit=='zero':d['strata'][0]['size']=0
            elif edit=='duplicate-rank':d['strata'][0]['rank']=2
            else:d['text']=d['text'].replace('1,11,1','1,11,')
            with self.subTest(edit=edit),self.assertRaises(toc.HTTPException):toc.compute_toc(toc.TOCInput(**d))
    def test_csv_and_http_and_exports(self):
        client=TestClient(app);d=example()
        inspect=client.post('/api/toc-inspect',json=dict(text='\ufeff'+d['text']));self.assertEqual(inspect.status_code,200);self.assertEqual(inspect.json()['observations'],14)
        response=client.post('/api/toc',json=d);self.assertEqual(response.status_code,200);self.assertEqual(response.json()['extent'],100)
        self.assertEqual(client.post('/api/toc',json={**d,'reference_column':'missing'}).status_code,400)
        for fmt in ('png','jpeg'):
            response=client.post('/api/toc-plot',json={**d,'fmt':fmt,'width':4,'height':4,'labels':True,'point':4})
            self.assertEqual(response.status_code,200)
            image=Image.open(io.BytesIO(response.content));self.assertEqual(image.size,(1200,1200));self.assertAlmostEqual(image.info['dpi'][0],300,places=1)
if __name__=='__main__':unittest.main()
