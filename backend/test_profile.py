"""Check plotted interval geometry against the scientific results."""
import io
import unittest
from unittest.mock import patch
import numpy as np
from matplotlib.container import ErrorbarContainer
from PIL import Image
import engine

class ProfileTests(unittest.TestCase):
    def draw(self, **options):
        d=engine.Plot(names=['Forest','Crop'],matrix=[[90,10],[5,95]],chart='accuracy',**options)
        fig,ax=engine.plt.subplots()
        self.addCleanup(engine.plt.close,fig)
        engine.draw_accuracy_profile(d,ax,['#007b78','#a74627','#d9a248'])
        errors=[x for x in ax.containers if isinstance(x,ErrorbarContainer)]
        return d,ax,errors
    def test_analytical_and_bootstrap_endpoints(self):
        for reps in (0,100):
            d,ax,errors=self.draw(reps=reps)
            expected=engine.compute(engine.Data(**d.model_dump()))['class_ci']
            keys=['User accuracy','Producer accuracy']+(['F1'] if reps else [])
            self.assertEqual(len(errors),len(keys))
            for j,(key,artist) in enumerate(zip(keys,errors)):
                segments=artist.lines[2][0].get_segments()
                np.testing.assert_allclose([s[:,0] for s in segments],np.asarray(expected[key])*100)
                np.testing.assert_allclose([s[0,1] for s in segments],np.arange(2)+(j-1)*.25)
    def test_disabled(self):
        _,ax,errors=self.draw(show_intervals=False,reps=100)
        self.assertEqual(errors,[])
        self.assertEqual(len(ax.patches),6)
        self.assertNotIn('95%',ax.get_xlabel())
    def test_percentile_bounds_are_not_clipped_to_estimate(self):
        d=engine.Plot(names=['A','B'],matrix=[[9,1],[1,9]],reps=100)
        result=engine.compute(engine.Data(**d.model_dump()))
        result['class_ci']['F1']=[[.1,.2],[.3,.4]]
        with patch.object(engine,'compute',return_value=result):
            _,_,errors=self.draw(reps=100)
        np.testing.assert_allclose([s[:,0] for s in errors[-1].lines[2][0].get_segments()],[[10,20],[30,40]])
    def test_undefined_class_and_exports(self):
        for fmt in ('png','jpeg'):
            result=engine.plot(engine.Plot(names=['A','Absent'],matrix=[[10,0],[0,0]],chart='accuracy',fmt=fmt,width=4,height=3))
            image=Image.open(io.BytesIO(result.body))
            self.assertEqual(image.size,(1200,900))
            self.assertAlmostEqual(image.info['dpi'][0],300,places=1)
        result=engine.plot(engine.Plot(names=['Forest','Crop'],matrix=[[90,10],[5,95]],chart='accuracy'))
        from pathlib import Path
        Path('/tmp/accuracy-profile-ci.png').write_bytes(result.body)

if __name__=='__main__':unittest.main()
