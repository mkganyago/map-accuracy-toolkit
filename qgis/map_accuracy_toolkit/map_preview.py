"""Native QGIS 3.4 preview; private display layers never alter source styling."""
import html
import math
from qgis.PyQt.QtCore import Qt, QEvent, QTimer
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QSlider, QCheckBox, QFrame, QProgressDialog, QApplication, QScrollArea)
from qgis.core import (QgsMapLayerStore, QgsProject, QgsRasterLayer, QgsVectorLayer,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsRectangle, QgsPointXY,
    QgsFeature, QgsGeometry, QgsMarkerSymbol, QgsRendererCategory,
    QgsCategorizedSymbolRenderer, QgsFeatureRequest, QgsRasterBandStats,
    QgsSingleBandGrayRenderer, QgsContrastEnhancement)
from qgis.gui import QgsMapCanvas, QgsMapToolPan, QgsMapToolEmitPoint
from .layers import _value

BASEMAPS = [
    ('Esri.WorldImagery','https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',19,
     'Tiles © Esri — Esri, Vantor, Earthstar Geographics and the GIS User Community'),
    ('Google Hybrid','https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',20,'Map data and imagery © Google'),
    ('OpenTopoMap','https://a.tile.opentopomap.org/{z}/{x}/{y}.png',17,
     'Map data © OpenStreetMap contributors, SRTM | Style © OpenTopoMap (CC-BY-SA)')]
COLORS = [('agreement','#007b78'),('disagreement','#cc3927'),('excluded','#777777')]

class MapPreview(QWidget):
    def __init__(self, sources, parent=None, label_maps=None):
        super().__init__(parent)
        self.sources = sources
        self.label_maps=label_maps or (lambda:({},{}))
        self.store = QgsMapLayerStore(self)
        self.base_store = QgsMapLayerStore(self)
        self.base_cache = {}
        self.raster = self.points = None
        self.source_ids = []
        self.dirty = True
        self._updating = False
        self._disposed = False
        self._pending_extent = None
        layout = QVBoxLayout(self)
        self.source_label = QLabel('Choose a classified raster and reference points on Data & matrix → Raster at reference points, then update this preview.')
        self.source_label.setWordWrap(True); layout.addWidget(self.source_label)
        row = QHBoxLayout()
        row.addWidget(QLabel('Basemap'))
        self.basemap = QComboBox()
        for name,_,_,_ in BASEMAPS: self.basemap.addItem(name,name)
        self.basemap.addItem('None — native raster grid (offline)','none')
        row.addWidget(self.basemap)
        row.addWidget(QLabel('Raster opacity'))
        self.opacity = QSlider(Qt.Horizontal); self.opacity.setRange(0,100); self.opacity.setValue(65); self.opacity.setMaximumWidth(180)
        row.addWidget(self.opacity)
        self.opacity_label = QLabel('65%'); row.addWidget(self.opacity_label)
        self.show_legend = QCheckBox('Show legend'); self.show_legend.setChecked(True); row.addWidget(self.show_legend)
        self.update_button = QPushButton('Update preview from selected layers'); self.update_button.clicked.connect(self.refresh_sources); row.addWidget(self.update_button)
        layout.addLayout(row)
        self.canvas = QgsMapCanvas(self)
        self.canvas.setMinimumHeight(280); self.canvas.setCanvasColor(QColor('#ede7dd'))
        self.canvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:3857'))
        layout.addWidget(self.canvas,1)
        self.pan_tool = QgsMapToolPan(self.canvas)
        self.inspect_tool = QgsMapToolEmitPoint(self.canvas); self.inspect_tool.canvasClicked.connect(self.inspect_point)
        self.canvas.setMapTool(self.pan_tool)
        self.controls = QFrame(self.canvas.viewport()); self.controls.setStyleSheet('QFrame{background:#fffdf9;border:1px solid #cdbda9;border-radius:5px}')
        controls = QVBoxLayout(self.controls); controls.setContentsMargins(3,3,3,3); controls.setSpacing(2)
        self.zoom_in = self.control('+','Zoom in',self.canvas.zoomIn,controls)
        self.zoom_out = self.control('−','Zoom out',self.canvas.zoomOut,controls)
        self.pan_button = self.control('Pan','Drag to pan',self.activate_pan,controls); self.pan_button.setCheckable(True); self.pan_button.setChecked(True)
        self.inspect_button = self.control('Inspect','Inspect a reference point',self.activate_inspect,controls); self.inspect_button.setCheckable(True)
        self.fit_button = self.control('Fit','Fit raster and points',self.fit,controls)
        self.legend_panel=QScrollArea(self.canvas.viewport()); self.legend_panel.setWidgetResizable(True); self.legend_panel.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.legend = QLabel(); self.legend.setTextFormat(Qt.RichText); self.legend.setWordWrap(True); self.legend.setAlignment(Qt.AlignTop|Qt.AlignLeft)
        self.legend_panel.setWidget(self.legend)
        self.legend.setStyleSheet('background:#fffdf9;color:#35271f;border:1px solid #cdbda9;border-radius:5px;padding:8px')
        self.attribution = QLabel(self.canvas.viewport()); self.attribution.setWordWrap(True)
        self.attribution.setStyleSheet('background:#fffdf9;color:#35271f;padding:3px;font-size:9px')
        self.details = QLabel('Select Inspect, then click a reference point to see its map value and reference label.')
        self.details.setWordWrap(True); self.details.setTextFormat(Qt.PlainText); layout.addWidget(self.details)
        self.status = QLabel('The display is reprojected by QGIS. Pixel extraction uses the original raster. Basemaps need internet access and disclose the visible extent to their provider; check imagery dates before interpreting them as reference data.')
        self.status.setWordWrap(True); layout.addWidget(self.status)
        self.canvas.viewport().installEventFilter(self)
        self.basemap.currentIndexChanged.connect(self.change_basemap)
        self.opacity.valueChanged.connect(self.change_opacity)
        self.show_legend.toggled.connect(self.set_legend_visible)
        QgsProject.instance().layersWillBeRemoved.connect(self.layers_removed)
        self.position_overlays()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0,self.apply_pending_extent)

    def apply_pending_extent(self):
        if not self._disposed and self.isVisible() and self._pending_extent is not None:
            extent=self._pending_extent; self._pending_extent=None
            self.canvas.setExtent(extent); self.canvas.refresh()

    def control(self, text, tip, slot, layout):
        button = QPushButton(text); button.setToolTip(tip); button.setAccessibleName(tip)
        button.setFixedWidth(96); button.clicked.connect(slot); layout.addWidget(button); return button

    def eventFilter(self, obj, event):
        if obj is self.canvas.viewport() and event.type() in (QEvent.Resize,QEvent.Show):
            self.position_overlays()
            if self._pending_extent is not None and self.canvas.viewport().width()>0 and self.isVisible():
                extent=self._pending_extent; self._pending_extent=None
                self.canvas.setExtent(extent); self.canvas.refresh()
        return super().eventFilter(obj,event)

    def position_overlays(self):
        width=self.canvas.viewport().width(); height=self.canvas.viewport().height()
        self.controls.adjustSize(); self.controls.move(8,8); self.controls.raise_()
        legend_width=min(255,max(135,width//3)); self.legend_panel.setFixedSize(legend_width,min(300,max(120,height-55)))
        self.legend.setFixedWidth(legend_width-25); self.legend.setMinimumHeight(max(100,self.legend.heightForWidth(legend_width-25)))
        self.legend_panel.move(max(5,width-legend_width-8),max(8,height-self.legend_panel.height()-40)); self.legend_panel.raise_()
        self.attribution.setFixedWidth(max(100,width-15)); self.attribution.adjustSize()
        self.attribution.move(5,max(0,height-self.attribution.height()-4)); self.attribution.raise_()

    def mark_dirty(self, *args):
        self.dirty=True
        self.status.setText('Layer inputs changed. Update the map preview to display the current raster, band and reference field.')

    def refresh_sources(self):
        if self._updating or self._disposed: return
        raster,points,field,band,selected=self.sources()
        if raster is None or not raster.isValid():
            self.status.setText('Choose a valid classified raster on Data & matrix → Raster at reference points.'); return
        if not raster.crs().isValid() or not 1<=band<=raster.bandCount():
            self.status.setText('The raster needs a valid CRS and an existing band.'); return
        self._updating=True
        progress=None
        try:
            clone=raster.clone()
            if clone.renderer().usesBands()!=[band]:
                provider=clone.dataProvider()
                renderer=QgsSingleBandGrayRenderer(provider,band)
                stats=provider.bandStatistics(band,QgsRasterBandStats.Min|QgsRasterBandStats.Max,QgsRectangle(),250000)
                contrast=QgsContrastEnhancement(provider.dataType(band))
                contrast.setMinimumValue(stats.minimumValue); contrast.setMaximumValue(stats.maximumValue)
                contrast.setContrastEnhancementAlgorithm(QgsContrastEnhancement.StretchToMinimumMaximum)
                renderer.setContrastEnhancement(contrast); clone.setRenderer(renderer)
            clone.renderer().setOpacity(self.opacity.value()/100.)
            observations=QgsVectorLayer('Point?crs='+raster.crs().authid() if raster.crs().authid() else 'Point','Reference point preview','memory')
            observations.setCrs(raster.crs())
            from qgis.PyQt.QtCore import QVariant
            from qgis.core import QgsField
            observations.dataProvider().addAttributes([QgsField(n,QVariant.String) for n in ('source_id','map_value','reference','status','reason')]); observations.updateFields()
            features=[]; omitted=0; count=0; truncated=False
            if points is not None and points.isValid():
                if not points.crs().isValid(): raise ValueError('The reference point layer needs a valid CRS.')
                if points.fields().indexFromName(field)<0: raise ValueError('Choose the reference class field before updating the preview.')
                transform=QgsCoordinateTransform(points.crs(),raster.crs(),QgsProject.instance())
                provider=raster.dataProvider()
                progress=QProgressDialog('Sampling display points…','Cancel',0,10000,self); progress.setWindowModality(Qt.WindowModal); progress.setMinimumDuration(300)
                source=points.getSelectedFeatures() if selected else points.getFeatures()
                for original in source:
                    if count>=10000: truncated=True; break
                    count+=1
                    if count%128==0:
                        progress.setValue(count); QApplication.processEvents()
                        if progress.wasCanceled(): raise ValueError('Map preview cancelled; the previous preview is retained.')
                    geometry=original.geometry()
                    if geometry.isNull() or geometry.isEmpty() or geometry.isMultipart() or geometry.type()!=0:
                        omitted+=1; continue
                    try: point=transform.transform(QgsPointXY(geometry.asPoint()))
                    except Exception:
                        omitted+=1; continue
                    if not math.isfinite(point.x()) or not math.isfinite(point.y()): omitted+=1; continue
                    reference=_value(original,field); value,ok=provider.sample(point,band)
                    reason=''
                    if not reference: reason='Missing reference label'
                    elif not ok or not math.isfinite(value): reason='Outside raster or NoData'
                    elif provider.sourceHasNoDataValue(band) and provider.useSourceNoDataValue(band) and value==provider.sourceNoDataValue(band): reason='NoData'
                    elif any(interval.contains(value) for interval in provider.userNoDataValues(band)): reason='User NoData'
                    elif value!=round(value): reason='Non-integer class value'
                    map_value=str(int(value)) if ok and math.isfinite(value) and value==round(value) else ''
                    map_labels,reference_labels=self.label_maps()
                    status='excluded' if reason else 'agreement' if map_labels.get(map_value,map_value)==reference_labels.get(reference,reference) else 'disagreement'
                    feature=QgsFeature(observations.fields()); feature.setGeometry(QgsGeometry.fromPointXY(point)); feature.setAttributes([str(original.id()),map_value,reference,status,reason]); features.append(feature)
            observations.dataProvider().addFeatures(features); observations.updateExtents()
            categories=[]
            for name,color in COLORS:
                symbol=QgsMarkerSymbol.createSimple({'name':'circle','color':color,'outline_color':'white','outline_width':'0.25','size':'2'})
                categories.append(QgsRendererCategory(name,symbol,name.capitalize()))
            observations.setRenderer(QgsCategorizedSymbolRenderer('status',categories))
            self.canvas.stopRendering(); self.canvas.setLayers([]); self.store.removeAllMapLayers()
            self.raster=clone; self.points=observations; self.store.addMapLayer(clone); self.store.addMapLayer(observations)
            self.source_ids=[layer.id() for layer in (raster,points) if layer is not None]
            self.source_label.setText('Raster: '+raster.name()+' · band '+str(band)+' · Reference: '+(points.name() if points else 'not selected')+' · '+('selected points only' if selected else 'all points'))
            self.change_basemap(); self.update_legend(); self.fit(); self.dirty=False
            self.details.setText('Preview: '+str(len(features))+' point locations; '+str(omitted)+' missing/non-point geometries or invalid coordinates omitted.'+(' Only the first 10,000 source features are previewed; accuracy calculations still use all selected input observations.' if truncated else '')+' Select Inspect to examine a point.')
            self.status.setText('Preview updated. Source layer styling is unchanged. Basemap tiles are external context, not independently validated reference labels.')
        except Exception as error:
            self.status.setText('Could not update the map preview: '+str(error))
        finally:
            if progress is not None: progress.close()
            self._updating=False

    def change_basemap(self, *args):
        key=self.basemap.currentData(); base=None
        previous=self.canvas.mapSettings().destinationCrs()
        destination=self.raster.crs() if key=='none' and self.raster is not None else QgsCoordinateReferenceSystem('EPSG:3857')
        if key!='none':
            spec=next(b for b in BASEMAPS if b[0]==key)
            if key not in self.base_cache:
                from urllib.parse import urlencode
                layer=QgsRasterLayer(urlencode({'type':'xyz','url':spec[1],'zmin':0,'zmax':spec[2]}),spec[0],'wms')
                if layer.isValid(): self.base_store.addMapLayer(layer); self.base_cache[key]=layer
            base=self.base_cache.get(key)
            self.attribution.setText(spec[3]+' · Basemap: '+key)
        else: self.attribution.setText('Native raster grid · no basemap tile requests')
        extent=QgsRectangle(self.canvas.extent())
        self.canvas.stopRendering(); self.canvas.setDestinationCrs(destination)
        self.canvas.setLayers([layer for layer in (self.points,self.raster,base) if layer is not None])
        if previous.isValid() and previous!=destination and not extent.isEmpty():
            try: self.canvas.setExtent(QgsCoordinateTransform(previous,destination,QgsProject.instance()).transformBoundingBox(extent))
            except Exception: self.fit()
        self.canvas.refresh(); self.position_overlays()

    def change_opacity(self, value):
        self.opacity_label.setText(str(value)+'%')
        if self.raster is not None:
            self.raster.renderer().setOpacity(value/100.); self.raster.triggerRepaint(); self.canvas.refresh()

    def set_legend_visible(self, visible):
        self.legend.setVisible(visible); self.legend_panel.setVisible(visible)

    def update_legend(self):
        rows=['<b>Reference points</b>']
        rows.extend('<span style="color:'+color+'">●</span> '+name.capitalize() for name,color in COLORS)
        rows.append('<br><b>Map classes / raster renderer</b>')
        if self.raster is not None:
            items=self.raster.renderer().legendSymbologyItems()
            for label,color in items[:100]:
                rows.append('<span style="color:'+color.name()+'">■</span> '+html.escape(str(self.label_maps()[0].get(str(label),label))))
            if len(items)>100: rows.append('First 100 renderer entries shown.')
            if not items: rows.append(html.escape(self.raster.name()))
        self.legend.setText('<br>'.join(rows)); self.set_legend_visible(self.show_legend.isChecked()); self.position_overlays()

    def fit(self):
        extent=None
        for layer in (self.raster,self.points):
            if layer is None or layer.extent().isEmpty(): continue
            try: box=QgsCoordinateTransform(layer.crs(),self.canvas.mapSettings().destinationCrs(),QgsProject.instance()).transformBoundingBox(layer.extent())
            except Exception: continue
            if extent is None: extent=QgsRectangle(box)
            else: extent.combineExtentWith(box)
        if extent is not None:
            extent.scale(1.08)
            if self.isVisible(): self.canvas.setExtent(extent); self.canvas.refresh()
            else: self._pending_extent=extent

    def activate_pan(self):
        self.canvas.setMapTool(self.pan_tool); self.pan_button.setChecked(True); self.inspect_button.setChecked(False)

    def activate_inspect(self):
        self.canvas.setMapTool(self.inspect_tool); self.pan_button.setChecked(False); self.inspect_button.setChecked(True)

    def inspect_point(self, point, button=None):
        if self.points is None: return
        try:
            crs=self.canvas.mapSettings().destinationCrs()
            forward=QgsCoordinateTransform(self.points.crs(),crs,QgsProject.instance())
            inverse=QgsCoordinateTransform(crs,self.points.crs(),QgsProject.instance())
            radius=self.canvas.mapUnitsPerPixel()*12
            box=inverse.transformBoundingBox(QgsRectangle(point.x()-radius,point.y()-radius,point.x()+radius,point.y()+radius))
            best=None; distance=radius*radius
            for feature in self.points.getFeatures(QgsFeatureRequest().setFilterRect(box)):
                location=forward.transform(QgsPointXY(feature.geometry().asPoint()))
                d=(location.x()-point.x())**2+(location.y()-point.y())**2
                if d<=distance: best=feature; distance=d
            if best is None: self.details.setText('No reference point within 12 display pixels. Zoom in and click nearer to a point.'); return
            self.points.selectByIds([best.id()])
            self.details.setText('Point '+_value(best,'source_id')+' · '+_value(best,'status')+' · Map value: '+(_value(best,'map_value') or '—')+' · Reference: '+(_value(best,'reference') or '—')+(' · '+_value(best,'reason') if _value(best,'reason') else ''))
        except Exception as error: self.details.setText('Could not inspect the point: '+str(error))

    def snapshot(self):
        e=self.canvas.extent()
        return {'basemap':self.basemap.currentData(),'opacity':self.opacity.value(),'legend':self.show_legend.isChecked(),
                'extent':[e.xMinimum(),e.yMinimum(),e.xMaximum(),e.yMaximum()],
                'crs':self.canvas.mapSettings().destinationCrs().authid(),'raster_id':self.source_ids[0] if self.source_ids else None,
                'sources':{'raster':self.sources()[0].id() if self.sources()[0] else None,'points':self.sources()[1].id() if self.sources()[1] else None,
                'reference_field':self.sources()[2],'band':self.sources()[3],'selected_only':self.sources()[4]}}

    def restore(self, state):
        index=self.basemap.findData(state.get('basemap','none')); self.basemap.setCurrentIndex(max(0,index))
        self.opacity.setValue(int(state.get('opacity',65))); self.show_legend.setChecked(state.get('legend',True))
        self.refresh_sources()
        if self.raster is not None and state.get('extent') and state.get('crs'):
            crs=QgsCoordinateReferenceSystem(state['crs'])
            self._pending_extent=QgsCoordinateTransform(crs,self.canvas.mapSettings().destinationCrs(),QgsProject.instance()).transformBoundingBox(QgsRectangle(*state['extent']))
            if self.isVisible(): self.canvas.setExtent(self._pending_extent); self._pending_extent=None; self.canvas.refresh()

    def layers_removed(self, ids):
        if any(str(i) in self.source_ids for i in ids):
            self.canvas.stopRendering(); self.canvas.setLayers([]); self.store.removeAllMapLayers()
            self.raster=self.points=None; self.source_ids=[]; self.dirty=True
            self.status.setText('A source layer was removed. Choose current layers and update the preview.')

    def dispose(self):
        self._disposed=True
        try: QgsProject.instance().layersWillBeRemoved.disconnect(self.layers_removed)
        except (TypeError,RuntimeError): pass
        self.canvas.stopRendering(); self.canvas.setLayers([]); self.store.removeAllMapLayers(); self.base_store.removeAllMapLayers()
        self.base_cache={}; self.raster=self.points=None
