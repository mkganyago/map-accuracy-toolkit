import io,unittest
from PIL import Image
from fastapi.testclient import TestClient
from main import app,Data,compute,Plot,plot,Plan,plan,Import,load,Records,compare
EX=dict(names=['C1','C2','C3','C4'],matrix=[[70 if i==j else 10 for j in range(4)] for i in range(4)],weights=[1,2,3,4],design='strat')
class Tests(unittest.TestCase):
    def test_pontius(self):
        r=compute(Data(**EX));g=r['overall']
        for k,v in [('Overall accuracy',.7),('Quantity',.08),('Exchange',.2),('Shift',.02)]:self.assertAlmostEqual(g[k],v)
        self.assertAlmostEqual(sum(r['column_proportion']),1)
    def test_modes(self):
        r=compute(Data(**EX,mode='change'));self.assertNotIn('Overall accuracy',r['overall']);self.assertNotIn('User accuracy',r['class_metrics']);self.assertAlmostEqual(r['overall']['Total change'],.3)
    def test_olofsson(self):
        r=compute(Data(names=['a','b','c','d'],matrix=[[66,0,5,4],[0,55,8,12],[1,0,153,11],[2,1,9,313]],weights=[200000,150000,3200000,6450000],design='strat',area=10000))
        self.assertAlmostEqual(r['overall']['Overall accuracy'],.9465118881118881,places=9)
        self.assertAlmostEqual(sum(r['class_metrics']['Adjusted area']),10000)
    def test_imports(self):
        self.assertEqual(load(Import(text='map_class,ref_class\nA,A\nB,A\nB,B',kind='pairs'))['matrix'],[[1,0],[1,1]])
        self.assertEqual(load(Import(text=',A,B\nA,4,1\nB,2,5',kind='matrix'))['matrix'],[[4,1],[2,5]])
    def test_plan(self):
        r=plan(Plan(names=['A','B'],weights=[1,2],anticipated=[.8,.9]));self.assertLessEqual(r['se'],.02);self.assertGreaterEqual(min(r['allocation']),20)
    def test_bootstrap(self):
        r=compute(Data(**EX,reps=100));self.assertIn('Kappa',r['overall_ci']);self.assertIn('F1',r['class_ci'])
    def test_compare(self):
        rs=[{'map_class':'A','ref_class':'A','model_b':'B','block_id':'1'},{'map_class':'B','ref_class':'B','model_b':'B','block_id':'2'}];r=compare(Records(records=rs,reps=100));self.assertEqual(r['model_a'],1);self.assertEqual(r['difference'],.5);self.assertEqual(r['method'],'Spatial block bootstrap')
    def test_figures(self):
        for mode,keys in [('accuracy',['heatmap','accuracy','intervals','area','sources','category_sources','components','category_components','category_intensity','component_intensity']),('change',['heatmap','gainloss','components','category_components','category_intensity','component_intensity','transition','gain_uniform','loss_uniform'])]:
            for k in keys:
                with self.subTest(mode=mode,chart=k):
                    im=Image.open(io.BytesIO(plot(Plot(**EX,mode=mode,chart=k,width=4,height=3)).body));self.assertEqual(im.size,(1200,900));self.assertAlmostEqual(im.info['dpi'][0],300,places=1)
        im=Image.open(io.BytesIO(plot(Plot(**EX,chart='components',fmt='jpeg',width=4,height=3)).body));self.assertEqual(im.info['dpi'],(300,300));self.assertEqual(im.size,(1200,900))
    def test_http(self):
        c=TestClient(app);r=c.post('/api/compute',json=EX);self.assertEqual(r.status_code,200);self.assertAlmostEqual(r.json()['overall']['Overall accuracy'],.7);self.assertEqual(c.post('/api/compute',json={**EX,'matrix':[[0]]}).status_code,400)
if __name__=='__main__':unittest.main()
