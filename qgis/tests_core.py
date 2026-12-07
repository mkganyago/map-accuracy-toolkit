"""Scientific parity, legacy syntax, packaging and strict-import tests without QGIS."""
import ast
import importlib.util
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'qgis'))
from map_accuracy_toolkit import engine as plugin
from map_accuracy_toolkit.records import from_records, load_pairs, load_matrix, metric_rows
from map_accuracy_toolkit.report import html_report
spec=importlib.util.spec_from_file_location('web_engine',str(ROOT/'backend/engine.py'))
web=importlib.util.module_from_spec(spec);sys.modules[spec.name]=web;spec.loader.exec_module(web)

class CoreTests(unittest.TestCase):
    def test_parity(self):
        examples=[dict(names=['Forest','Crop'],matrix=[[90,10],[5,95]],weights=[8000,2000],area=10000),dict(names=['A','B','C'],matrix=[[12,3,1],[4,9,2],[2,1,8]],weights=[4,3,3],area=100)]
        for example in examples:
            for mode in ('accuracy','validation','change'):
                for design in ('srs','strat'):
                    for reps in (0,100):
                        payload=dict(example,mode=mode,design=design,reps=reps)
                        self.assertEqual(plugin.compute(plugin.Data(**payload)),web.compute(web.Data(**payload)))
    def test_figures(self):
        from PIL import Image
        data=dict(names=['F','C'],matrix=[[90,10],[5,95]])
        for mode,charts in [('accuracy',['heatmap','accuracy','intervals','area','sources','category_sources','components','category_components','category_intensity','component_intensity']),('change',['heatmap','gainloss','components','category_components','category_intensity','component_intensity','transition','gain_uniform','loss_uniform'])]:
            for key in charts:
                with self.subTest(mode=mode,key=key):
                    result=plugin.plot(plugin.Plot(**dict(data,mode=mode,chart=key,width=4,height=3)))
                    image=Image.open(io.BytesIO(result.body));self.assertEqual(image.size,(1200,900));self.assertAlmostEqual(image.info['dpi'][0],300,places=1)
    def test_plan_compare(self):
        data=dict(names=['F','C'],weights=[8,2],anticipated=[.9,.95])
        self.assertEqual(plugin.plan(plugin.Plan(**data)),web.plan(web.Plan(**data)))
        records=load_pairs((ROOT/'examples/paired_samples.csv').read_text())[1]
        self.assertEqual(plugin.compare(plugin.Records(records=records,reps=100)),web.compare(web.Records(records=records,reps=100)))
    def test_strict_imports(self):
        data,records=load_pairs('\ufeffmap_class,ref_class\nF,F\nC,F\nC,C\n')
        self.assertEqual(data['matrix'],[[1,1],[0,1]])
        for text in ['map_class,ref_class\nF,F,extra','map_class,ref_class\nF','map_class,ref_class,block_id\nF,F,one\nC,C,']:
            with self.assertRaises(ValueError):load_pairs(text)
    def test_strict_matrix_import(self):
        self.assertEqual(load_matrix(',F,C\nF,90,10\nC,5,95')['matrix'],[[90,10],[5,95]])
        for text in [',F,C\nC,90,10\nF,5,95',',F,F\nF,1,1\nF,1,1',',F,C\nF,1.5,1\nC,1,1',',F,C\nF,1,1']:
            with self.assertRaises(ValueError):load_matrix(text)
    def test_report_escaped(self):
        data=dict(names=['<script>alert(1)</script>','C'],matrix=[[9,1],[2,8]],weights=[1,1],design='srs',mode='accuracy',area=None,reps=0)
        result=plugin.compute(plugin.Data(**data));report=html_report(data,result,{})
        self.assertNotIn('<script>',report);self.assertIn('&lt;script&gt;',report)
        self.assertEqual(metric_rows(result,data['names'],[]),[])
    def test_legacy_syntax_and_zip(self):
        root=ROOT/'qgis/map_accuracy_toolkit'
        for file in root.rglob('*.py'):ast.parse(file.read_text(),feature_version=(3,6))
        with zipfile.ZipFile(ROOT/'qgis/releases/map_accuracy_toolkit-0.1.2-beta.zip') as archive:
            names=archive.namelist();self.assertTrue(all(name.startswith('map_accuracy_toolkit/') for name in names))
            for required in ['metadata.txt','__init__.py','dialog.py','engine.py','README.md','LICENSE','help/index.html','branding/brand.json','branding/map-accuracy-toolkit.png','branding.py']:
                self.assertIn('map_accuracy_toolkit/'+required,names)
            self.assertFalse(any('__pycache__' in name for name in names))

if __name__=='__main__':unittest.main()
