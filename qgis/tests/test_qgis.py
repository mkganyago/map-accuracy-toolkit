"""Run with QGIS's Python (including 3.4's Python 3.6) and QT_QPA_PLATFORM=offscreen."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'qgis'))
from qgis.core import (QgsApplication,Qgis,QgsVectorLayer,QgsFeature,QgsGeometry,QgsPointXY,QgsProject,QgsRasterLayer,QgsCoordinateReferenceSystem,QgsCoordinateTransform)
from qgis.PyQt.QtWidgets import QMainWindow
from osgeo import gdal,osr
import numpy as np
app=QgsApplication([],False);app.initQgis()
from map_accuracy_toolkit.layers import attribute_records,raster_records,raster_population
from map_accuracy_toolkit import engine
from map_accuracy_toolkit.dialog import AccuracyDialog,PRACTICE
from map_accuracy_toolkit.plugin import MapAccuracyPlugin
print('Real QGIS runtime:',Qgis.QGIS_VERSION,'Python:',sys.version)

class Iface:
    def __init__(self):self.window=QMainWindow();self.actions=[]
    def mainWindow(self):return self.window
    def addPluginToMenu(self,menu,action):self.actions.append(action)
    def addToolBarIcon(self,action):pass
    def removePluginMenu(self,menu,action):self.actions.remove(action)
    def removeToolBarIcon(self,action):pass

def vector():
    layer=QgsVectorLayer('Point?crs=EPSG:4326&field=ref:string&field=pred:string&field=block:string','Reference observations','memory')
    features=[]
    for x,y,ref,pred,block in [(.5,1.5,'1','1','B1'),(1.5,1.5,'2','1','B1'),(.5,.5,'2','2','B2'),(1.5,.5,'1','1','B2'),(9,9,'1','1','B3')]:
        feature=QgsFeature(layer.fields());feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x,y)));feature.setAttributes([ref,pred,block]);features.append(feature)
    layer.dataProvider().addFeatures(features);layer.updateExtents();return layer

def wait_task(dialog):
    deadline=time.monotonic()+45
    while dialog._task is not None and time.monotonic()<deadline:
        app.processEvents();time.sleep(.02)
    if dialog._task is not None:raise AssertionError('Background QGIS task timed out')

class QgisTests(unittest.TestCase):
    def setUp(self):
        self.ui_errors=[]
        self.warning_patch=patch('map_accuracy_toolkit.dialog.QMessageBox.warning',side_effect=lambda *args:self.ui_errors.append(str(args)))
        self.warning_patch.start()
        self.temp=tempfile.TemporaryDirectory();self.points=vector();QgsProject.instance().addMapLayer(self.points)
        path=os.path.join(self.temp.name,'classes.tif');driver=gdal.GetDriverByName('GTiff');ds=driver.Create(path,2,2,1,gdal.GDT_Int16)
        ds.SetGeoTransform((0,1,0,2,0,-1));crs=osr.SpatialReference();crs.ImportFromEPSG(4326);ds.SetProjection(crs.ExportToWkt())
        ds.GetRasterBand(1).SetNoDataValue(-9999);ds.GetRasterBand(1).WriteArray(np.array([[1,2],[1,-9999]],dtype=np.int16));ds=None
        self.raster=QgsRasterLayer(path,'Categorical raster');QgsProject.instance().addMapLayer(self.raster)
    def tearDown(self):
        QgsProject.instance().removeAllMapLayers();self.raster=None;self.points=None;self.temp.cleanup()
        self.warning_patch.stop()
        self.assertEqual(self.ui_errors,[])
    def test_attribute_pairs_and_selection(self):
        data,records,audit=attribute_records(self.points,'pred','ref',block_field='block')
        self.assertEqual(sum(map(sum,data['matrix'])),5);self.assertEqual(len(records),5);self.assertEqual(audit['skipped'],0)
        ids=[f.id() for f in self.points.getFeatures()][:2];self.points.selectByIds(ids)
        selected,records,audit=attribute_records(self.points,'pred','ref',selected=True)
        self.assertEqual(sum(map(sum,selected['matrix'])),2);self.assertTrue(audit['selected_only'])
    def test_raster_nodata_and_crs(self):
        data,records,audit=raster_records(self.points,'ref',self.raster,block_field='block')
        self.assertEqual(data['matrix'],[[1,1],[0,1]]);self.assertEqual(audit['used'],3);self.assertEqual(audit['skipped'],2)
        mercator=QgsVectorLayer('Point?crs=EPSG:3857&field=ref:string','Reprojected reference','memory')
        transform=QgsCoordinateTransform(self.points.crs(),mercator.crs(),QgsProject.instance());features=[]
        for original in self.points.getFeatures():
            feature=QgsFeature(mercator.fields());geometry=QgsGeometry(original.geometry());geometry.transform(transform);feature.setGeometry(geometry);feature.setAttributes([original['ref']]);features.append(feature)
        mercator.dataProvider().addFeatures(features);mercator.updateExtents()
        other,_,audit2=raster_records(mercator,'ref',self.raster)
        self.assertEqual(other['matrix'],data['matrix']);self.assertIn('3857',audit2['crs_transform'])
        self.assertEqual(self.points.featureCount(),5)
    def test_scrollable_workspace_small_screens_and_fonts(self):
        from qgis.PyQt.QtCore import QPoint
        from qgis.PyQt.QtGui import QFont
        iface=Iface();dialog=AccuracyDialog(iface);dialog.show()
        def settle():
            for _ in range(5):app.processEvents()
        settle()
        screen=app.desktop().availableGeometry(iface.window)
        self.assertLessEqual(dialog.width(),screen.width());self.assertLessEqual(dialog.height(),screen.height())
        self.assertEqual(dialog.tab_selector.count(),dialog.tabs.count())
        for width,height in [(640,480),(480,360),(360,280)]:
            dialog.resize(width,height);settle()
            self.assertEqual((dialog.width(),dialog.height()),(width,height))
            self.assertGreater(dialog.workspace_scroll.verticalScrollBar().maximum(),0)
            self.assertGreater(dialog.workspace_scroll.horizontalScrollBar().maximum(),0)
            top=dialog.tab_selector.mapTo(dialog,QPoint(0,0))
            for index in range(dialog.tabs.count()):
                dialog.tab_selector.setCurrentIndex(index);settle()
                self.assertEqual(dialog.tabs.currentIndex(),index)
                self.assertTrue(dialog.rect().contains(dialog.tab_selector.geometry()))
            dialog.workspace_scroll.ensureWidgetVisible(dialog.run_button,12,12);settle()
            position=dialog.run_button.mapTo(dialog.workspace_scroll.viewport(),QPoint(0,0))
            self.assertTrue(dialog.workspace_scroll.viewport().rect().contains(position))
            self.assertTrue(dialog.workspace_scroll.viewport().rect().contains(position+QPoint(dialog.run_button.width()-1,dialog.run_button.height()-1)), 'Window {}x{}, viewport {}, button {} at {}, scroll {}/{}'.format(width,height,dialog.workspace_scroll.viewport().rect(),dialog.run_button.size(),position,dialog.workspace_scroll.horizontalScrollBar().value(),dialog.workspace_scroll.verticalScrollBar().value()))
            self.assertEqual(dialog.tab_selector.mapTo(dialog,QPoint(0,0)),top)
        # Larger fonts must expand the scrollable content, not the outer window.
        font=QFont(dialog.font());font.setPointSize(20);dialog.setFont(font);dialog.resize(640,480);settle()
        self.assertEqual((dialog.width(),dialog.height()),(640,480))
        self.assertGreater(dialog.workspace.width(),dialog.workspace_scroll.viewport().width())
        self.assertGreater(dialog.workspace.height(),dialog.workspace_scroll.viewport().height())
        dialog.tab_selector.setCurrentIndex(dialog.tabs.indexOf(dialog.input_page));settle()
        folder=ROOT/'qgis/test-artifacts';folder.mkdir(exist_ok=True)
        dialog.grab().save(str(folder/'qgis-small-screen-top.png'))
        dialog.workspace_scroll.ensureWidgetVisible(dialog.run_button,12,12);settle()
        dialog.grab().save(str(folder/'qgis-small-screen-bottom.png'))
        dialog.run_button.click();wait_task(dialog)
        self.assertAlmostEqual(dialog.result['overall']['Overall accuracy'],.925)
        dialog.tabs.setCurrentIndex(dialog.tabs.count()-1);settle()
        self.assertEqual(dialog.tab_selector.currentText(),'Disclaimer')
        dialog.dispose();dialog.close();iface.window.close()

    def test_tutorial_first_and_classification_information(self):
        from qgis.PyQt.QtCore import QTimer,QPoint
        from qgis.PyQt.QtWidgets import QTextBrowser,QLabel
        iface=Iface();dialog=AccuracyDialog(iface);dialog.show();app.processEvents()
        self.assertEqual(dialog.tabs.tabText(0),'Tutorial')
        self.assertEqual(dialog.tab_selector.itemText(0),'Tutorial')
        self.assertEqual(dialog.tabs.tabText(1),'Classification Raster Analysis')
        self.assertEqual(dialog.tab_selector.itemText(1),'Classification Raster Analysis')
        dialog.tabs.setCurrentWidget(dialog.raster_page)
        for _ in range(5):app.processEvents()
        help_position=dialog.raster_help_button.mapTo(dialog.workspace_scroll.viewport(),QPoint(0,0))
        self.assertTrue(dialog.workspace_scroll.viewport().rect().contains(help_position))
        self.assertTrue(dialog.workspace_scroll.viewport().rect().contains(help_position+QPoint(dialog.raster_help_button.width()-1,dialog.raster_help_button.height()-1)))
        dialog.raster.setLayer(self.raster);dialog.points.setLayer(self.points);dialog.raster_ref.setField('ref');dialog.band.setValue(1)
        before=dialog.collect();seen=[];timer=QTimer();timer.setSingleShot(True)
        folder=ROOT/'qgis/test-artifacts';folder.mkdir(exist_ok=True)
        def close_information():
            popup=app.activeModalWidget()
            if popup is not None:
                browser=popup.findChild(QTextBrowser);seen.append((popup.windowTitle(),browser.toPlainText()))
                popup.grab().save(str(folder/'qgis-classification-information.png'));popup.reject()
        timer.timeout.connect(close_information);timer.start(0)
        try:dialog.raster_help_button.click()
        finally:timer.stop()
        self.assertEqual(len(seen),1);self.assertEqual(seen[0][0],'Classification Raster Analysis')
        for text in ['Workflow','Inputs and sampling','Match class codes','NoData','CC BY 4.0']:self.assertIn(text,seen[0][1])
        self.assertEqual(dialog.collect(),before);self.assertEqual(dialog.raster_ref.currentField(),'ref');self.assertEqual(dialog.band.value(),1)
        inline=' '.join(w.text() for w in dialog.raster_page.findChildren(QLabel))
        self.assertNotIn('Points are transformed to the raster CRS',inline)
        dialog.grab().save(str(folder/'qgis-classification-tab.png'))
        dialog.import_raster();self.assertEqual(dialog.collect()['matrix'],[[1,1],[0,1]])
        self.assertIs(dialog.tabs.currentWidget(),dialog.input_page)
        dialog.tabs.setCurrentWidget(dialog.tutorial_page);app.processEvents()
        block=dialog.help_browser.document().begin()
        while block.isValid():
            lines=block.layout()
            for i in range(1,lines.lineCount()):self.assertGreaterEqual(lines.lineAt(i).y()-lines.lineAt(i-1).y(),8)
            fragment=block.begin()
            while not fragment.atEnd():
                item=fragment.fragment()
                if item.isValid() and item.charFormat().isImageFormat():
                    image=item.charFormat().toImageFormat();self.assertGreater(image.width(),0);self.assertLessEqual(image.width(),520);self.assertGreater(image.height(),0)
                fragment+=1
            block=block.next()
        dialog.grab().save(str(folder/'qgis-tutorial-first.png'))
        dialog.dispose();dialog.close();iface.window.close()

    def test_native_workspace_and_tasks(self):
        iface=Iface();dialog=AccuracyDialog(iface);dialog.show();app.processEvents()
        warnings=[]
        with patch('map_accuracy_toolkit.dialog.QMessageBox.warning',side_effect=lambda *args:warnings.append(str(args))):
            dialog.run_analysis();wait_task(dialog)
            self.assertAlmostEqual(dialog.result['overall']['Overall accuracy'],.925)
            self.assertEqual(dialog.tabs.count(),10);self.assertGreater(dialog.results_table.rowCount(),10)
            self.assertFalse(dialog.brand_logo.pixmap().isNull())
            self.assertIn('Beta',dialog.release_label.text())
            self.assertIn('spatial-analytics@synthia.co.za',dialog.contact_label.text())
            self.assertIn('mailto:spatial-analytics@synthia.co.za',dialog.contact_label.text())
            dialog.tabs.setCurrentWidget(dialog.metrics_page);app.processEvents()
            folder=ROOT/'qgis/test-artifacts';folder.mkdir(exist_ok=True)
            dialog.grab().save(str(folder/'qgis-metrics.png'))
            dialog.tabs.setCurrentWidget(dialog.input_page);dialog.grab().save(str(folder/'qgis-input.png'))
            dialog.tabs.setCurrentWidget(dialog.figures_page)
            self.assertEqual(dialog.chart.findData('intervals'),-1)
            dialog.chart.setCurrentIndex(dialog.chart.findData('accuracy'))
            self.assertTrue(dialog.show_intervals.isChecked())
            dialog.render_plot('png',False);wait_task(dialog)
            with_intervals=dialog.plot_bytes
            dialog.show_intervals.setChecked(False)
            self.assertIsNone(dialog.plot_bytes)
            dialog.render_plot('png',False);wait_task(dialog)
            self.assertNotEqual(with_intervals,dialog.plot_bytes)
            dialog.show_intervals.setChecked(True)
            dialog.render_plot('png',False);wait_task(dialog)
            self.assertTrue(dialog.plot_bytes.startswith(b'\x89PNG'));dialog.grab().save(str(folder/'qgis-figures.png'))
            dialog.load_data(dict(PRACTICE,weights=[8000,2000],design='strat',area=10000),[],{'operation':'test'})
            dialog.run_analysis();wait_task(dialog);self.assertAlmostEqual(dialog.result['class_metrics']['Adjusted area'][0],7300)
            from map_accuracy_toolkit.records import load_pairs
            data,records=load_pairs((ROOT/'examples/paired_samples.csv').read_text());dialog.load_data(data,records)
            dialog.run_compare();wait_task(dialog);self.assertEqual(dialog.comparison['difference'],0)
            self.assertEqual(dialog.comparison['method'],'Spatial block bootstrap')
            # Changing only population weights keeps pairing; count edits discard it.
            dialog.matrix.item(0,1).setText('100');self.assertEqual(len(dialog.records),8)
            dialog.matrix.item(0,2).setText('99');self.assertEqual(dialog.records,[])
            self.assertEqual(warnings,[])
        dialog.dispose();dialog.close();iface.window.close()
    def test_exports_sessions_planning_and_cancel(self):
        iface=Iface();dialog=AccuracyDialog(iface)
        from map_accuracy_toolkit.records import load_pairs
        data,records=load_pairs((ROOT/'examples/paired_samples.csv').read_text())
        dialog.load_data(data,records,{'operation':'Export test'});dialog.run_analysis();wait_task(dialog)
        outputs=[('metrics.csv',dialog.export_metrics),('results.json',dialog.export_json),('report.html',dialog.export_html),('matrix.csv',dialog.export_matrix),('session.json',dialog.save_session)]
        for name,operation in outputs:
            print('Testing export:',name,flush=True)
            path=os.path.join(self.temp.name,name)
            with patch('map_accuracy_toolkit.dialog.QFileDialog.getSaveFileName',return_value=(path,'')):operation()
            self.assertGreater(os.path.getsize(path),20)
            if name=='report.html':
                self.assertIn('spatial-analytics@synthia.co.za',Path(path).read_text())
                self.assertIn('data:image/png;base64,',Path(path).read_text())
        print('Testing session restoration',flush=True)
        dialog.load_data(dict(PRACTICE),[])
        with patch('map_accuracy_toolkit.dialog.QFileDialog.getOpenFileName',return_value=(os.path.join(self.temp.name,'session.json'),'')):dialog.load_session()
        self.assertEqual(len(dialog.records),8);self.assertEqual(dialog.collect()['matrix'],data['matrix'])
        for i in range(dialog.plan_table.rowCount()):dialog.plan_table.item(i,1).setText('100')
        print('Testing planner task',flush=True)
        dialog.run_plan();wait_task(dialog);self.assertIsNotNone(dialog.plan)
        print('Testing cancellation',flush=True)
        applied=[];dialog._submit('Cancel test',lambda:time.sleep(.15) or 1,applied.append)
        self.assertFalse(dialog.mode.isEnabled());self.assertFalse(dialog.tab_selector.isEnabled());dialog.cancel_task();wait_task(dialog)
        self.assertEqual(applied,[]);self.assertTrue(dialog.mode.isEnabled());self.assertTrue(dialog.tab_selector.isEnabled())
        dialog.dispose();dialog.close();iface.window.close()

    def test_disclaimer_acceptance_and_tab(self):
        import json
        from qgis.PyQt.QtCore import QSettings,QTimer
        from map_accuracy_toolkit import disclaimer
        settings=QSettings(os.path.join(self.temp.name,'acceptance.ini'),QSettings.IniFormat)
        settings.clear();gate=disclaimer.DisclaimerAcceptance(settings);iface=Iface()
        def choose(acceptance,accept):
            seen=[];timer=QTimer();timer.setSingleShot(True)
            def finish():
                popup=app.activeModalWidget();seen.append(popup)
                if isinstance(popup,disclaimer.DisclaimerDialog):
                    (popup.accept_button if accept else popup.close_button).click()
            timer.timeout.connect(finish);timer.start(0)
            try:result=acceptance.ensure(iface.window)
            finally:timer.stop()
            self.assertEqual(len(seen),1);return result
        self.assertFalse(choose(gate,False));self.assertIsNone(settings.value(disclaimer.SETTINGS_KEY+'version'))
        self.assertTrue(choose(gate,True));self.assertEqual(settings.value(disclaimer.SETTINGS_KEY+'version'),disclaimer.VERSION)
        self.assertTrue(settings.value(disclaimer.SETTINGS_KEY+'acceptedAt'))
        with patch('map_accuracy_toolkit.disclaimer.DisclaimerDialog.exec_',side_effect=AssertionError('Unexpected repeat popup')):
            self.assertTrue(gate.ensure());self.assertTrue(disclaimer.DisclaimerAcceptance(QSettings(settings.fileName(),QSettings.IniFormat)).ensure())
        with patch('map_accuracy_toolkit.disclaimer.VERSION','updated wording'):
            self.assertTrue(choose(gate,True));self.assertEqual(settings.value(disclaimer.SETTINGS_KEY+'version'),'updated wording')
        source=json.loads((ROOT/'frontend/src/disclaimer.json').read_text())
        self.assertEqual(disclaimer.NOTICE,source)
        dialog=AccuracyDialog(iface);self.assertEqual(dialog.tabs.tabText(dialog.tabs.count()-1),'Disclaimer')
        content=dialog.disclaimer_page.browser.toPlainText()
        for section in source['sections']:self.assertIn(section['title'],content);self.assertIn(section['text'],content)
        target=os.path.join(self.temp.name,'disclaimer.txt')
        with patch('map_accuracy_toolkit.disclaimer.QFileDialog.getSaveFileName',return_value=(target,'')):dialog.disclaimer_page.save_button.click()
        self.assertEqual(Path(target).read_text(),disclaimer.plain_text())
        folder=ROOT/'qgis/test-artifacts';folder.mkdir(exist_ok=True)
        dialog.show();dialog.tabs.setCurrentWidget(dialog.disclaimer_page);app.processEvents();dialog.grab().save(str(folder/'qgis-disclaimer-tab.png'))
        popup=disclaimer.DisclaimerDialog(iface.window);popup.show();app.processEvents()
        # Qt rich text must lay out wrapped lines without overlap, on legacy Qt too.
        for browser in [popup.page.browser,dialog.disclaimer_page.browser]:
            block=browser.document().begin()
            while block.isValid():
                lines=block.layout()
                for i in range(1,lines.lineCount()):self.assertGreaterEqual(lines.lineAt(i).y()-lines.lineAt(i-1).y(),8)
                block=block.next()
        popup.grab().save(str(folder/'qgis-disclaimer-popup.png'));popup.reject()
        dialog.dispose();dialog.close();iface.window.close()

    def test_plugin_requires_disclaimer_acceptance(self):
        from qgis.PyQt.QtCore import QSettings
        from map_accuracy_toolkit.disclaimer import DisclaimerAcceptance
        iface=Iface();plugin=MapAccuracyPlugin(iface);plugin.initGui()
        plugin.acceptance=DisclaimerAcceptance(QSettings(os.path.join(self.temp.name,'gate.ini'),QSettings.IniFormat))
        with patch('map_accuracy_toolkit.disclaimer.DisclaimerDialog.exec_',return_value=0):plugin.run()
        self.assertIsNone(plugin.dialog)
        with patch('map_accuracy_toolkit.disclaimer.DisclaimerDialog.exec_',return_value=1):plugin.run()
        self.assertIsNotNone(plugin.dialog)
        with patch('map_accuracy_toolkit.disclaimer.DisclaimerDialog.exec_',side_effect=AssertionError('Unexpected repeat popup')):plugin.run()
        plugin.unload();iface.window.close()

    def test_plugin_lifecycle(self):
        iface=Iface();plugin=MapAccuracyPlugin(iface);plugin.initGui();self.assertEqual(len(iface.actions),1)
        with patch.object(plugin.acceptance,'ensure',return_value=True):plugin.run()
        self.assertIsNotNone(plugin.dialog);plugin.unload();self.assertEqual(iface.actions,[]);iface.window.close()
    def test_basemap_preview_and_source_isolation(self):
        iface=Iface(); dialog=AccuracyDialog(iface)
        dialog.raster.setLayer(self.raster); dialog.points.setLayer(self.points); dialog.raster_ref.setField('ref')
        preview=dialog.map_preview
        preview.basemap.setCurrentIndex(preview.basemap.findData('none'))
        before=set(QgsProject.instance().mapLayers())
        opacity=self.raster.renderer().opacity()
        preview.refresh_sources()
        self.assertFalse(preview.dirty,preview.status.text())
        self.assertEqual(set(QgsProject.instance().mapLayers()),before)
        self.assertEqual(preview.points.featureCount(),5)
        counts={}
        for feature in preview.points.getFeatures(): counts[feature['status']]=counts.get(feature['status'],0)+1
        self.assertEqual(counts,{'agreement':2,'disagreement':1,'excluded':2})
        preview.opacity.setValue(25)
        self.assertAlmostEqual(preview.raster.renderer().opacity(),.25)
        self.assertAlmostEqual(self.raster.renderer().opacity(),opacity)
        dialog.show(); dialog.tabs.setCurrentWidget(preview)
        for _ in range(10): app.processEvents(); time.sleep(.02)
        preview.fit(); app.processEvents()
        width=preview.canvas.extent().width()
        preview.zoom_in.click(); app.processEvents()
        self.assertLess(preview.canvas.extent().width(),width)
        preview.activate_inspect(); preview.inspect_point(QgsPointXY(.5,1.5))
        self.assertIn('Map value: 1',preview.details.text())
        preview.inspect_point(QgsPointXY(1.5,.5)); self.assertIn('excluded',preview.details.text()); self.assertNotIn('Could not',preview.details.text())
        self.assertIn('Reference points',preview.legend.text())
        preview.show_legend.setChecked(False); self.assertTrue(preview.legend.isHidden())
        preview.show_legend.setChecked(True); preview.activate_pan()
        for name in ('Esri.WorldImagery','Google Hybrid','OpenTopoMap'):
            preview.basemap.setCurrentIndex(preview.basemap.findData(name)); app.processEvents()
            self.assertIn(name,preview.base_cache)
            self.assertEqual(preview.base_cache[name].providerType(),'wms')
            self.assertIn(name,preview.attribution.text())
        preview.basemap.setCurrentIndex(preview.basemap.findData('none'))
        state=preview.snapshot(); preview.opacity.setValue(90); preview.restore(state)
        self.assertEqual(preview.opacity.value(),25)
        self.assertEqual(preview.canvas.mapSettings().destinationCrs(),self.raster.crs())
        folder=ROOT/'qgis/test-artifacts'; folder.mkdir(exist_ok=True)
        dialog.grab().save(str(folder/'qgis-map-preview.png'))
        dialog.dispose(); dialog.close(); iface.window.close()

    def test_public_example_map_preview(self):
        root=ROOT/'frontend/public/examples/tinigua'
        raster=QgsRasterLayer(str(root/'classified.tif'),'Tinigua classified raster')
        points=QgsVectorLayer(str(root/'reference.gpkg'),'Tinigua reference points','ogr')
        self.assertTrue(raster.isValid()); self.assertTrue(points.isValid())
        QgsProject.instance().addMapLayer(raster); QgsProject.instance().addMapLayer(points)
        iface=Iface(); dialog=AccuracyDialog(iface)
        dialog.raster.setLayer(raster); dialog.points.setLayer(points); dialog.raster_ref.setField('ref_class')
        preview=dialog.map_preview
        preview.basemap.setCurrentIndex(preview.basemap.findData('none')); preview.refresh_sources()
        self.assertFalse(preview.dirty,preview.status.text())
        counts={}
        for feature in preview.points.getFeatures(): counts[feature['status']]=counts.get(feature['status'],0)+1
        self.assertEqual(counts,{'agreement':477,'disagreement':23})
        dialog.show(); dialog.tabs.setCurrentWidget(preview)
        for _ in range(25): app.processEvents(); time.sleep(.02)
        preview.fit(); preview.canvas.refresh()
        for _ in range(25): app.processEvents(); time.sleep(.02)
        folder=ROOT/'qgis/test-artifacts'; folder.mkdir(exist_ok=True)
        dialog.grab().save(str(folder/'qgis-map-tinigua.png'))
        dialog.dispose(); dialog.close(); iface.window.close()

    def test_katanino_demo_population_and_quality(self):
        import json
        from map_accuracy_toolkit.class_matching import matched_population
        folder=ROOT/'examples/katanino'; b=json.loads((folder/'benchmark.json').read_text())
        iface=Iface(); dialog=AccuracyDialog(iface); dialog.load_katanino(); wait_task(dialog)
        self.assertEqual(dialog.result_data['matrix'],b['matrix']); self.assertAlmostEqual(dialog.result['overall']['Overall accuracy'],.9)
        self.assertEqual(dialog.result['class_ci'],{}); self.assertEqual(dialog.result['overall_ci'],{})
        self.assertEqual(dialog.provenance['dataset']['licence'],'CC BY 4.0')
        self.assertTrue(dialog.reference_quality.descriptive.isChecked())
        self.assertIn('map_code',dialog.records[0])
        population=raster_population(dialog.raster.currentLayer())
        self.assertEqual(population['counts'],b['population_pixel_counts'])
        with self.assertRaises(ValueError):matched_population(population['counts'],dialog.map_labels,dialog.result_data['names'])
        original_opacity=dialog.raster.currentLayer().renderer().opacity()
        dialog.map_preview.basemap.setCurrentIndex(dialog.map_preview.basemap.findData('none')); dialog.map_preview.refresh_sources()
        statuses={}
        for f in dialog.map_preview.points.getFeatures():statuses[f['status']]=statuses.get(f['status'],0)+1
        self.assertEqual(statuses,{'agreement':171,'disagreement':19})
        self.assertEqual(dialog.raster.currentLayer().renderer().opacity(),original_opacity)
        dialog.reference_quality.checks['dates'].setCurrentText('Issue identified')
        dialog.run_analysis();wait_task(dialog)
        self.assertTrue(any('Map and reference dates' in w for w in dialog.result['warnings']))
        path=os.path.join(self.temp.name,'katanino-session.json')
        with patch('map_accuracy_toolkit.dialog.QFileDialog.getSaveFileName',return_value=(path,'')):dialog.save_session()
        dialog.reference_quality.checks['dates'].setCurrentText('Checked — acceptable')
        with patch('map_accuracy_toolkit.dialog.QFileDialog.getOpenFileName',return_value=(path,'')):dialog.load_session()
        self.assertEqual(dialog.reference_quality.checks['dates'].currentText(),'Issue identified')
        self.assertEqual(dialog.map_labels,{'1':'Forest','2':'Non-forest'})
        dialog.show();dialog.tabs.setCurrentWidget(dialog.map_preview)
        for _ in range(25):app.processEvents();time.sleep(.02)
        dialog.map_preview.fit();dialog.map_preview.canvas.refresh()
        for _ in range(25):app.processEvents();time.sleep(.02)
        folder=ROOT/'qgis/test-artifacts';folder.mkdir(exist_ok=True)
        dialog.grab().save(str(folder/'qgis-katanino.png'))
        dialog.tabs.setCurrentWidget(dialog.quality_scroll);app.processEvents()
        dialog.grab().save(str(folder/'qgis-reference-quality.png'))
        dialog.dispose();dialog.close();iface.window.close()


    def test_class_matching_and_population_controls(self):
        from qgis.PyQt.QtWidgets import QDialog,QTableWidget
        iface=Iface();dialog=AccuracyDialog(iface)
        dialog.raster.setLayer(self.raster);dialog.points.setLayer(self.points);dialog.raster_ref.setField('ref')
        def accept_matching(window):
            table=window.findChild(QTableWidget)
            for i in range(table.rowCount()):table.item(i,2).setText('Forest' if table.item(i,1).text()=='1' else 'Crop')
            return QDialog.Accepted
        with patch('map_accuracy_toolkit.dialog.QDialog.exec_',accept_matching):dialog.configure_class_matching()
        self.assertEqual(dialog.map_labels,{'1':'Forest','2':'Crop'})
        dialog.import_raster();self.assertEqual(dialog.collect()['names'],['Crop','Forest'])
        original=dialog.collect()
        with patch('map_accuracy_toolkit.dialog.QDialog.exec_',return_value=QDialog.Rejected):dialog.calculate_population()
        self.assertEqual(dialog.collect(),original)
        with patch('map_accuracy_toolkit.dialog.QDialog.exec_',return_value=QDialog.Accepted):dialog.calculate_population()
        self.assertEqual(dialog.collect()['weights'],[1,2]);self.assertEqual(dialog.collect()['design'],'srs')
        self.assertEqual(dialog.provenance['population_count']['valid_pixels'],3)
        dialog.dispose();dialog.close();iface.window.close()

    def test_population_masks_zero_cancellation_and_matching(self):
        from map_accuracy_toolkit.class_matching import matched_population
        self.assertEqual(raster_population(self.raster)['counts'],{'1':2,'2':1})
        with self.assertRaises(ValueError):raster_population(self.raster,progress=lambda done,total:False)
        _,records,_=raster_records(self.points,'ref',self.raster,map_labels={'1':'Forest','2':'Crop'},reference_labels={'1':'Forest','2':'Crop'})
        self.assertEqual(set(r['map_class'] for r in records),{'Forest','Crop'})
        self.assertTrue(all('map_code' in r and 'reference_code' in r for r in records))
        path=os.path.join(self.temp.name,'zero.tif');ds=gdal.GetDriverByName('GTiff').Create(path,2,2,1,gdal.GDT_Byte)
        ds.SetGeoTransform((0,1,0,2,0,-1));crs=osr.SpatialReference();crs.ImportFromEPSG(4326);ds.SetProjection(crs.ExportToWkt());ds.GetRasterBand(1).WriteArray(np.array([[0,1],[2,0]],dtype=np.uint8));ds=None
        layer=QgsRasterLayer(path,'Zero is valid')
        self.assertEqual(raster_population(layer)['counts'],{'0':2,'1':1,'2':1})
        from qgis.core import QgsRasterRange
        layer.dataProvider().setUserNoDataValue(1,[QgsRasterRange(0,0)])
        self.assertEqual(raster_population(layer)['counts'],{'1':1,'2':1})
        layer=None

    def test_original_stratum_ui_and_intervals(self):
        iface=Iface();dialog=AccuracyDialog(iface)
        records=[dict(map_class='A',ref_class='A',stratum='wet'),dict(map_class='B',ref_class='A',stratum='wet'),dict(map_class='A',ref_class='B',stratum='dry'),dict(map_class='B',ref_class='B',stratum='dry')]
        data=dict(PRACTICE,names=['A','B'],matrix=[[1,1],[1,1]],weights=[0,0],design='record-strat',reps=500)
        dialog.load_data(data,records)
        table=dialog.reference_quality.population_table
        self.assertEqual(table.rowCount(),2)
        for i in range(table.rowCount()):table.item(i,2).setText('20' if table.item(i,0).text()=='wet' else '80')
        dialog.run_analysis();wait_task(dialog)
        self.assertAlmostEqual(dialog.result['class_metrics']['User accuracy'][0],.2)
        self.assertIn('F1',dialog.result['class_ci'])
        dialog.chart.setCurrentIndex(dialog.chart.findData('accuracy'));dialog.render_plot('png',False);wait_task(dialog)
        self.assertTrue(dialog.plot_bytes.startswith(b'\x89PNG'))
        dialog.dispose();dialog.close();iface.window.close()

    def test_all_figures_legacy_matplotlib(self):
        for mode,keys in [('accuracy',['heatmap','accuracy','intervals','area','sources','category_sources','components','category_components','category_intensity','component_intensity']),('change',['heatmap','gainloss','components','category_components','category_intensity','component_intensity','transition','gain_uniform','loss_uniform'])]:
            for key in keys:
                output=engine.plot(engine.Plot(**dict(PRACTICE,mode=mode,chart=key,width=3,height=3)))
                self.assertTrue(output.body.startswith(b'\x89PNG'))

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(QgisTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    app.exitQgis()
    sys.exit(0 if result.wasSuccessful() else 1)
