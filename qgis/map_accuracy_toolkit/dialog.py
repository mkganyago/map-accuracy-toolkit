"""Native Qt workspace. QGIS 3.4/Python 3.6 compatible; GPL-3.0-or-later."""
import copy
import csv
import html
import io
import json
import os
from pathlib import Path
from qgis.PyQt.QtCore import Qt, QUrl, QTimer
from qgis.PyQt.QtGui import QDesktopServices, QPixmap, QIcon
from qgis.PyQt.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog,
    QDialogButtonBox, QDoubleSpinBox, QGridLayout, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QLayout, QFrame, QSizePolicy,
    QSpinBox, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
    QVBoxLayout, QWidget, QProgressBar, QProgressDialog, QApplication, QInputDialog)
from qgis.core import QgsApplication, QgsTask, QgsMapLayerProxyModel
from qgis.gui import QgsMapLayerComboBox, QgsFieldComboBox
from . import engine, assessment
from .records import load_pairs, load_matrix, metric_rows, write_csv
from .report import html_report
from .layers import attribute_records, raster_records, raster_population
from .class_matching import match_records, matched_population
from .reference_quality import ReferenceQuality
from .map_preview import MapPreview
from .disclaimer import DisclaimerPage
from .branding import BRAND, CONTACT, CONTACT_URL, RELEASE, VERSION

ROOT = Path(__file__).resolve().parent
USER_ROLE = Qt.UserRole
CHECKED = Qt.Checked
UNCHECKED = Qt.Unchecked
PRACTICE = {'names':['Forest','Crop'],'matrix':[[90,10],[5,95]],'weights':[100,100],
            'design':'srs','area':None,'mode':'accuracy','reps':0}
CHARTS = [('heatmap','Confusion / transition matrix'),('accuracy','Accuracy profile'),
    ('area','Mapped vs adjusted proportions'),
    ('sources','Overall disagreement sources'),('category_sources','Class disagreement sources'),
    ('components','Overall quantity, exchange, shift'),('category_components','Class components'),
    ('category_intensity','Class gain/loss or error intensity'),('component_intensity','Component intensity'),
    ('gainloss','Persistence, gains and losses'),('transition','Transition intensity'),
    ('gain_uniform','Observed vs uniform gain'),('loss_uniform','Observed vs uniform loss')]
STYLE = '''QDialog{background:#f6f1e9;color:#35271f} QLabel{color:#4d3629} QTabWidget::pane{border:1px solid #ddcdbd;background:#fffdf9} QTabBar::tab{padding:9px 13px;background:#eee1d1;color:#6c5544} QTabBar::tab:selected{background:#007b78;color:white} QPushButton{padding:7px 11px;border:1px solid #d7bfaa;border-radius:5px;background:#fffaf3;color:#70452d} QPushButton:hover{background:#e1f0e8} QPushButton:disabled{color:#b9a391} QTableWidget,QListWidget,QTextBrowser,QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox{background:#fffdf9;color:#35271f;selection-background-color:#007b78;selection-color:white} QHeaderView::section{background:#e2efe7;padding:7px;border:0;color:#1c5c54} QProgressBar{border:1px solid #ddcdbd;background:#f8efdf} QProgressBar::chunk{background:#00aaa5}'''

def number(value):
    return '—' if value is None else '{:.6f}'.format(value)

def readonly(value):
    item = QTableWidgetItem(str(value))
    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    return item

class AccuracyDialog(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.iface = iface
        self.setWindowTitle('Map Accuracy Toolkit — Beta by SYNTHIA (QGIS)')
        self.setWindowIcon(QIcon(str(ROOT/'icon.svg')))
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint)
        self.setMinimumSize(320,240)
        screen=QApplication.desktop().availableGeometry(iface.mainWindow())
        self.resize(min(1180,int(screen.width()*.92)),min(900,int(screen.height()*.92)))
        self.setStyleSheet(STYLE)
        self._loading = False
        self._disposed = False
        self._task = None
        self.result = None
        self.result_data = None
        self.records = []
        self.map_labels={}; self.reference_labels={}; self.population_result=None
        self.provenance = {'operation':'Teaching example'}
        self.plot_bytes = None
        self.comparison = None
        self.help_data = json.loads((ROOT/'metric_help.json').read_text())
        root_layout=QVBoxLayout(self)
        navigation=QHBoxLayout();tab_label=QLabel('&Tab')
        self.tab_selector=QComboBox();self.tab_selector.setAccessibleName('Workspace tab')
        self.tab_selector.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.tab_selector.setMinimumWidth(0);tab_label.setBuddy(self.tab_selector)
        navigation.addWidget(tab_label);navigation.addWidget(self.tab_selector,1);root_layout.addLayout(navigation)
        self.workspace_scroll=QScrollArea();self.workspace_scroll.setWidgetResizable(True)
        self.workspace_scroll.setFrameShape(QFrame.NoFrame)
        self.workspace_scroll.setFocusPolicy(Qt.StrongFocus)
        self.workspace_scroll.setAccessibleName('Scrollable toolkit workspace')
        root_layout.addWidget(self.workspace_scroll,1)
        self.workspace=QWidget();layout=QVBoxLayout(self.workspace)
        # Let Qt recompute the natural minimum when fonts or display scaling change.
        layout.setSizeConstraint(QLayout.SetMinimumSize)
        header=QHBoxLayout()
        self.brand_logo=QLabel(); self.brand_logo.setAccessibleName('Map Accuracy Toolkit by SYNTHIA')
        pixmap=QPixmap(str(ROOT/'branding'/BRAND['logoFile']))
        x,y,width,height=BRAND['logoViewBox']
        self.brand_logo.setPixmap(pixmap.copy(x,y,width,height).scaled(520,88,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        header.addWidget(self.brand_logo);header.addStretch()
        brand_details=QVBoxLayout()
        self.release_label=QLabel('<b style="color:#007b78">Beta</b> · QGIS plugin '+VERSION)
        self.contact_label=QLabel('<a style="color:#007b78" href="'+CONTACT_URL+'">'+CONTACT+'</a>')
        self.contact_label.setOpenExternalLinks(True);self.contact_label.setTextInteractionFlags(Qt.TextBrowserInteraction)
        brand_details.addWidget(self.release_label);brand_details.addWidget(self.contact_label)
        header.addLayout(brand_details);layout.addLayout(header)
        note=QLabel('QGIS workspace · on-device calculations · map rows / reference columns')
        note.setStyleSheet('color:#007b78;border-bottom:2px solid #00aaa5;padding-bottom:8px;');layout.addWidget(note)
        settings = QGridLayout()
        self.mode = QComboBox()
        for label,key in [('Thematic map accuracy','accuracy'),('Change detection accuracy','validation'),('Temporal change analysis','change')]: self.mode.addItem(label,key)
        self.design = QComboBox()
        self.design.addItem('Unweighted / simple random','srs')
        self.design.addItem('Stratified by mapped class / T1','strat')
        self.design.addItem('Stratified by original observation field','record-strat')
        self.area = QDoubleSpinBox(); self.area.setRange(0,1e15); self.area.setDecimals(3); self.area.setSpecialValueText('Not supplied')
        self.units = QLineEdit('ha'); self.units.setMaximumWidth(75)
        self.reps = QComboBox()
        for n in (0,500,1000,5000): self.reps.addItem('No bootstrap' if not n else str(n)+' bootstrap',n)
        for index,(label,widget) in enumerate([('Purpose',self.mode),('Design',self.design),('Total area',self.area),('Units',self.units),('Intervals',self.reps)]):
            row,col=divmod(index,3);settings.addWidget(QLabel(label),row,col*2);settings.addWidget(widget,row,col*2+1)
        layout.addLayout(settings)
        self.tabs = QTabWidget(); self.tabs.setMinimumHeight(480); self.tabs.setUsesScrollButtons(True); layout.addWidget(self.tabs,1)
        self._help_tab(); self._input_tab(); self._metrics_tab(); self._figures_tab(); self._planning_tab(); self._comparison_tab(); self._quality_tab(); self._map_tab(); self._disclaimer_tab()
        self.tabs.setCurrentWidget(self.input_page)
        bottom = QHBoxLayout()
        self.status = QLabel('Load data and run analysis.'); self.status.setWordWrap(True)
        self.progress = QProgressBar(); self.progress.setRange(0,0); self.progress.setMaximumWidth(110); self.progress.hide()
        self.cancel = QPushButton('Cancel task'); self.cancel.clicked.connect(self.cancel_task); self.cancel.setEnabled(False)
        self.run_button = QPushButton('Run analysis'); self.run_button.setStyleSheet('background:#a74627;color:white;font-weight:bold'); self.run_button.clicked.connect(self.run_analysis)
        bottom.addWidget(self.status,1); bottom.addWidget(self.progress); bottom.addWidget(self.cancel); bottom.addWidget(self.run_button); layout.addLayout(bottom)
        for widget in (self.mode,self.design,self.reps): widget.currentIndexChanged.connect(self.invalidate)
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.area.valueChanged.connect(self.invalidate); self.units.textChanged.connect(self.invalidate)
        self.workspace_scroll.setWidget(self.workspace)
        for i in range(self.tabs.count()):self.tab_selector.addItem(self.tabs.tabText(i).replace('&&','&'))
        self.tab_selector.setCurrentIndex(self.tabs.currentIndex())
        self.tab_selector.currentIndexChanged.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(self._workspace_tab_changed)
        self.load_data(copy.deepcopy(PRACTICE),[],{'operation':'Teaching example'})

    def _workspace_tab_changed(self,index):
        self.tab_selector.blockSignals(True);self.tab_selector.setCurrentIndex(index);self.tab_selector.blockSignals(False)
        QTimer.singleShot(0,self._reveal_tab_controls)

    def _reveal_tab_controls(self):
        if self._disposed:return
        self.workspace_scroll.horizontalScrollBar().setValue(0)
        self.workspace_scroll.verticalScrollBar().setValue(self.tabs.y())

    def button(self, text, handler, row):
        widget = QPushButton(text.replace('ⓘ ','')); widget.clicked.connect(handler)
        if text.startswith('ⓘ'): widget.setIcon(QIcon(str(ROOT/'info.svg')))
        row.addWidget(widget); return widget

    def _input_tab(self):
        page = QWidget(); self.input_page=page; layout = QVBoxLayout(page)
        toolbar = QHBoxLayout()
        for text,handler in [('Load Forest/Crop example',self.practice),('Import matrix CSV',self.import_matrix),('Import paired CSV',self.import_pairs),('Export matrix CSV',self.export_matrix),('Save session',self.save_session),('Load session',self.load_session)]: self.button(text,handler,toolbar)
        layout.addLayout(toolbar)
        self.source_tabs = QTabWidget()
        attrs = QWidget(); form = QFormLayout(attrs)
        self.vector = QgsMapLayerComboBox(); self.vector.setFilters(QgsMapLayerProxyModel.VectorLayer)
        self.attribute_stratum=QgsFieldComboBox(); self.attribute_stratum.setAllowEmptyFieldName(True)
        self.map_field = QgsFieldComboBox(); self.ref_field = QgsFieldComboBox(); self.model_field = QgsFieldComboBox(); self.block_field = QgsFieldComboBox()
        for field in (self.model_field,self.block_field): field.setAllowEmptyFieldName(True)
        self.selected = QCheckBox('Selected features only')
        for label,widget in [('Vector / table layer',self.vector),('Mapped class',self.map_field),('Reference class',self.ref_field),('Original stratum (optional)',self.attribute_stratum),('Model B (optional)',self.model_field),('Block ID (optional)',self.block_field),('',self.selected)]: form.addRow(label,widget)
        self.vector.layerChanged.connect(self._vector_changed); self._vector_changed(self.vector.currentLayer())
        import_button = QPushButton('Import layer field pairs'); import_button.clicked.connect(self.import_attributes); form.addRow(import_button)
        self.raster_page=QWidget();raster_layout=QVBoxLayout(self.raster_page)
        intro=QHBoxLayout();flow=QLabel('RASTER + REFERENCE POINTS → PAIRED CSV → CONFUSION MATRIX');flow.setWordWrap(True)
        flow.setStyleSheet('font-weight:bold;color:#007b78');intro.addWidget(flow,1)
        self.raster_help_button=QPushButton();self.raster_help_button.setIcon(QIcon(str(ROOT/'info.svg')))
        self.raster_help_button.setAccessibleName('About Classification Raster Analysis')
        self.raster_help_button.setToolTip('Workflow, supported inputs and sampling details')
        self.raster_help_button.clicked.connect(self.show_raster_help);intro.addWidget(self.raster_help_button)
        raster_layout.addLayout(intro)
        demos=QHBoxLayout()
        self.button('Load Katanino 2020 demo',self.load_katanino,demos)
        citation=QLabel('<a href="https://doi.org/10.5281/zenodo.11204298">Picoli (2024), Katanino · CC BY 4.0</a>'); citation.setOpenExternalLinks(True); demos.addWidget(citation); demos.addStretch(); raster_layout.addLayout(demos)
        rasters = QWidget(); rf = QFormLayout(rasters)
        self.points = QgsMapLayerComboBox(); self.points.setFilters(QgsMapLayerProxyModel.PointLayer)
        self.raster = QgsMapLayerComboBox(); self.raster.setFilters(QgsMapLayerProxyModel.RasterLayer)
        self.raster_ref = QgsFieldComboBox(); self.raster_stratum=QgsFieldComboBox(); self.raster_stratum.setAllowEmptyFieldName(True); self.raster_block = QgsFieldComboBox(); self.raster_block.setAllowEmptyFieldName(True)
        self.points.layerChanged.connect(self._points_changed); self._points_changed(self.points.currentLayer())
        self.band = QSpinBox(); self.band.setRange(1,10000)
        self.raster_selected = QCheckBox('Selected reference points only')
        for label,widget in [('Reference points',self.points),('Reference class field',self.raster_ref),('Original stratum field (optional)',self.raster_stratum),('Block ID (optional)',self.raster_block),('Classified raster',self.raster),('Raster band',self.band),('',self.raster_selected)]: rf.addRow(label,widget)
        matching=QPushButton('Match class codes'); matching.clicked.connect(self.configure_class_matching); rf.addRow(matching)
        population=QPushButton('Calculate raster population sizes'); population.clicked.connect(self.calculate_population); rf.addRow(population)
        export_pairs=QPushButton('Export current paired CSV'); export_pairs.clicked.connect(self.export_pairs); rf.addRow(export_pairs)
        sample_button = QPushButton('Sample raster at reference points'); sample_button.clicked.connect(self.import_raster); rf.addRow(sample_button)
        self.raster_source_scroll=QScrollArea(); self.raster_source_scroll.setWidgetResizable(True); self.raster_source_scroll.setWidget(rasters)
        self.attribute_source_scroll=QScrollArea(); self.attribute_source_scroll.setWidgetResizable(True); self.attribute_source_scroll.setWidget(attrs)
        self.source_tabs.addTab(self.attribute_source_scroll,'QGIS attribute pairs')
        raster_layout.addWidget(self.raster_source_scroll,1)
        self.source_tabs.setMaximumHeight(295); layout.addWidget(self.source_tabs)
        self.audit = QLabel(''); self.audit.setWordWrap(True); layout.addWidget(self.audit)
        row = QHBoxLayout()
        for text,handler in [('Add class',self.add_class),('Remove selected class',self.remove_class),('Transpose',self.transpose)]: self.button(text,handler,row)
        row.addStretch(); layout.addLayout(row)
        self.matrix = QTableWidget(); self.matrix.setSelectionBehavior(QAbstractItemView.SelectRows); self.matrix.setSelectionMode(QAbstractItemView.SingleSelection)
        self.matrix.itemChanged.connect(self._matrix_changed); layout.addWidget(self.matrix,1)
        self.tabs.addTab(self.raster_page,'Classification Raster Analysis')
        self.tabs.addTab(page,'Data && matrix')

    def show_raster_help(self):
        dialog=QDialog(self);dialog.setWindowTitle('Classification Raster Analysis');dialog.setStyleSheet(STYLE)
        layout=QVBoxLayout(dialog)
        browser=QTextBrowser();browser.setAccessibleName('Classification Raster Analysis instructions');browser.setMinimumSize(0,0)
        sections=[('Workflow','Select a classified raster, reference point layer, reference class field and raster band. Use Match class codes to give equivalent map/reference codes a common name. Choose Sample raster at reference points to populate Data & matrix, then Run analysis.'),
            ('Inputs and sampling','Use a categorical raster and single-point geometries from layers already open in QGIS. File formats depend on the installed QGIS data providers. Points are transformed to the raster CRS and the original full-resolution containing pixel is sampled without interpolation. NoData, outside points and missing labels are excluded and counted. Source layers are not modified. Non-integer raster values and multipart points are rejected.'),
            ('Sampling fields and population sizes','Original stratum and spatial block fields are optional. Selected reference points only limits sampling to the selected features. Population pixel counts cover the entire raster and respect its masks and QGIS NoData settings. Review class coverage and the actual sampling design before applying population weights; pixel counts are not physical land areas.'),
            ('Demo data and exports','Load Katanino 2020 demo to reproduce 190 observations, matrix [[88, 1], [18, 83]] and 90% descriptive overall accuracy. Picoli (2024), Zenodo DOI 10.5281/zenodo.11204298, CC BY 4.0. The reference sampling design is undocumented and the valid code-0 population is unsampled. Export current paired CSV retains raw codes and common class names for use in the online toolkit.')]
        browser.setHtml('<style>h2,h3{color:#007b78}p{margin-top:8px;margin-bottom:14px}</style><h2>Classification Raster Analysis</h2>'+''.join('<h3>'+html.escape(title)+'</h3><p>'+html.escape(text)+'</p>' for title,text in sections))
        layout.addWidget(browser,1)
        close=QDialogButtonBox(QDialogButtonBox.Close);close.rejected.connect(dialog.reject);layout.addWidget(close)
        screen=QApplication.desktop().availableGeometry(self);dialog.resize(min(780,int(screen.width()*.9)),min(650,int(screen.height()*.9)))
        dialog.exec_()

    def _metrics_tab(self):
        page = QWidget(); self.metrics_page=page; layout = QVBoxLayout(page); toolbar = QHBoxLayout()
        self.button('Select all',lambda:self.select_metrics(True),toolbar); self.button('Clear all',lambda:self.select_metrics(False),toolbar)
        self.button('ⓘ Formula and reference',self.selected_metric_help,toolbar)
        self.button('Export selected CSV',self.export_metrics,toolbar); self.button('Export JSON',self.export_json,toolbar); self.button('Export HTML report',self.export_html,toolbar)
        layout.addLayout(toolbar)
        split = QSplitter(); self.metric_list = QListWidget(); self.metric_list.setMinimumWidth(230)
        self.metric_list.itemChanged.connect(self.populate_results); self.metric_list.itemDoubleClicked.connect(lambda item:self.show_metric_help(item.text()))
        self.results_table = QTableWidget(); self.results_table.setColumnCount(6); self.results_table.setHorizontalHeaderLabels(['Info','Metric','Class','Estimate','CI lower','CI upper'])
        split.addWidget(self.metric_list); split.addWidget(self.results_table); split.setStretchFactor(1,1); layout.addWidget(split,1)
        self.warning_text = QLabel(''); self.warning_text.setWordWrap(True); self.warning_text.setMaximumHeight(100); layout.addWidget(self.warning_text)
        self.tabs.addTab(page,'Metrics')

    def _figures_tab(self):
        page = QWidget(); self.figures_page=page; layout = QVBoxLayout(page); form = QGridLayout()
        self.chart = QComboBox()
        for key,label in CHARTS: self.chart.addItem(label,key)
        self.palette = QComboBox(); self.palette.addItems(['YlOrBr','Oranges','viridis','cividis','tab10','Set2','magma','plasma','coolwarm','RdYlBu'])
        self.fig_width = QDoubleSpinBox(); self.fig_height = QDoubleSpinBox()
        for widget,value in [(self.fig_width,7),(self.fig_height,5)]: widget.setRange(3,16); widget.setSingleStep(.5); widget.setValue(value)
        self.fig_font = QSpinBox(); self.fig_font.setRange(6,24); self.fig_font.setValue(10)
        self.focus = QComboBox()
        for index,(label,widget) in enumerate([('Figure',self.chart),('Palette',self.palette),('Width (in)',self.fig_width),('Height (in)',self.fig_height),('Font (pt)',self.fig_font),('Focus',self.focus)]):
            row,col=divmod(index,3);form.addWidget(QLabel(label),row,col*2);form.addWidget(widget,row,col*2+1)
        layout.addLayout(form)
        self.show_intervals=QCheckBox('Show 95% confidence intervals on Accuracy profile');self.show_intervals.setChecked(True)
        self.show_intervals.setToolTip('Analytical intervals for user/producer accuracy. F1 intervals require bootstrap replicates. Applies to preview and PNG/JPEG exports.')
        self.show_intervals.toggled.connect(self.invalidate_profile_preview)
        self.chart.currentIndexChanged.connect(lambda *args:self.show_intervals.setEnabled(self.chart.currentData()=='accuracy'))
        self.show_intervals.setEnabled(self.chart.currentData()=='accuracy');layout.addWidget(self.show_intervals)
        controls = QHBoxLayout()
        self.button('Generate preview',lambda:self.render_plot('png',False),controls)
        self.button('Export PNG · 300 dpi',lambda:self.render_plot('png',True),controls)
        self.button('Export JPEG · 300 dpi',lambda:self.render_plot('jpeg',True),controls)
        controls.addStretch(); layout.addLayout(controls)
        self.plot_preview = QLabel('Run analysis, then generate a figure.'); self.plot_preview.setAlignment(Qt.AlignCenter)
        self.plot_scroll = QScrollArea(); self.plot_scroll.setWidgetResizable(True); self.plot_scroll.setWidget(self.plot_preview); self.plot_preview.setMinimumSize(0,0); layout.addWidget(self.plot_scroll,1)
        self._preview_pixmap = None
        note = QLabel('The heatmap shows row percentages. Area comparison plots show proportions; area units are available in the metrics table. Temporal intensities are per interval.'); note.setWordWrap(True); layout.addWidget(note)
        self.tabs.addTab(page,'Figures')

    def _planning_tab(self):
        page = QWidget(); layout = QVBoxLayout(page); row = QHBoxLayout()
        self.target = QDoubleSpinBox(); self.target.setDecimals(4); self.target.setRange(.0001,.9999); self.target.setValue(.02); self.target.setSingleStep(.005)
        self.minimum = QSpinBox(); self.minimum.setRange(2,1000000); self.minimum.setValue(20)
        self.allocation = QComboBox()
        for label,key in [('Neyman optimal','neyman'),('Equal','equal'),('Proportional','proportional')]: self.allocation.addItem(label,key)
        for label,widget in [('Target SE',self.target),('Minimum per class',self.minimum),('Allocation',self.allocation)]: row.addWidget(QLabel(label)); row.addWidget(widget)
        self.button('Calculate sample plan',self.run_plan,row); self.button('Export plan CSV',self.export_plan,row)
        layout.addLayout(row)
        self.plan_table = QTableWidget(); self.plan_table.setColumnCount(4); self.plan_table.setHorizontalHeaderLabels(['Class','Population weight','Anticipated user accuracy','Recommended n'])
        self.plan_table.itemChanged.connect(self.invalidate_plan); layout.addWidget(self.plan_table,1)
        self.plan_result = QLabel('Supply population weights and anticipated class accuracies.'); self.plan_result.setWordWrap(True); layout.addWidget(self.plan_result)
        help_row = QHBoxLayout()
        for metric in ('Recommended n','Anticipated SE','95% margin'): self.button('ⓘ '+metric,lambda checked=False,key=metric:self.show_metric_help(key),help_row)
        layout.addLayout(help_row)
        self.tabs.addTab(page,'Sampling design')
        self.plan = None
        for widget in (self.target,self.minimum): widget.valueChanged.connect(self.invalidate_plan)
        self.allocation.currentIndexChanged.connect(self.invalidate_plan)

    def _comparison_tab(self):
        page = QWidget(); layout = QVBoxLayout(page)
        note = QLabel('Import individual paired records with model_b, optionally block_id. Comparisons are unweighted. Complete blocks trigger whole-block bootstrap, while the exact McNemar test still assumes independent pairs. Matrix/class edits discard paired records.'); note.setWordWrap(True); layout.addWidget(note)
        row = QHBoxLayout(); self.button('Run paired / block analysis',self.run_compare,row); self.button('Export comparison CSV',self.export_comparison,row); row.addStretch(); layout.addLayout(row)
        self.comparison_table = QTableWidget(); self.comparison_table.setColumnCount(3); self.comparison_table.setHorizontalHeaderLabels(['Info','Statistic','Value']); layout.addWidget(self.comparison_table,1)
        self.record_count = QLabel('No imported paired records.'); layout.addWidget(self.record_count)
        self.tabs.addTab(page,'Model comparison')

    def _help_tab(self):
        page = QWidget(); self.tutorial_page=page; layout = QVBoxLayout(page)
        self.help_browser = QTextBrowser(); self.help_browser.setOpenExternalLinks(True); self.help_browser.setSource(QUrl.fromLocalFile(str(ROOT/'help/index.html'))); layout.addWidget(self.help_browser)
        row = QHBoxLayout(); self.button('Open offline guide in browser',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/'help/index.html'))),row)
        self.button('Open illustrated web tutorial',lambda:QDesktopServices.openUrl(QUrl('https://mkganyago.github.io/map-accuracy-toolkit/#tutorial')),row)
        layout.addLayout(row)
        support=QLabel('Contact SYNTHIA: <a href="'+CONTACT_URL+'">'+CONTACT+'</a>');support.setOpenExternalLinks(True);layout.addWidget(support)
        self.tabs.addTab(page,'Tutorial')

    def _disclaimer_tab(self):
        self.disclaimer_page=DisclaimerPage(self)
        self.tabs.addTab(self.disclaimer_page,'Disclaimer')

    def _quality_tab(self):
        self.reference_quality=ReferenceQuality(self.invalidate,self)
        self.quality_scroll=QScrollArea(); self.quality_scroll.setWidgetResizable(True); self.quality_scroll.setWidget(self.reference_quality)
        self.tabs.addTab(self.quality_scroll,'Reference quality')
        self.reference_quality.descriptive.toggled.connect(lambda value:self.reps.setEnabled(not value and self.mode.currentData()!='change'))

    def _map_tab(self):
        self.map_preview=MapPreview(lambda:(self.raster.currentLayer(),self.points.currentLayer(),self.raster_ref.currentField(),self.band.value(),self.raster_selected.isChecked()),self,label_maps=lambda:(self.map_labels,self.reference_labels))
        self.tabs.addTab(self.map_preview,'Map preview')
        for signal in (self.raster.layerChanged,self.points.layerChanged,self.raster_ref.fieldChanged,self.raster_stratum.fieldChanged,self.band.valueChanged,self.raster_selected.toggled):
            signal.connect(self.map_preview.mark_dirty)
            signal.connect(self.reset_matching)
        self.tabs.currentChanged.connect(lambda index:self.map_preview.refresh_sources() if self.tabs.widget(index) is self.map_preview and self.map_preview.dirty else None)

    def _vector_changed(self, layer):
        for field in (self.map_field,self.ref_field,self.model_field,self.block_field,self.attribute_stratum): field.setLayer(layer)
        self.model_field.setField(''); self.block_field.setField(''); self.attribute_stratum.setField('')

    def _points_changed(self, layer):
        self.raster_ref.setLayer(layer); self.raster_stratum.setLayer(layer); self.raster_stratum.setField(''); self.raster_block.setLayer(layer); self.raster_block.setField('')

    def _mode_changed(self):
        temporal = self.mode.currentData() == 'change'
        self.reps.setEnabled(not temporal and not self.reference_quality.descriptive.isChecked())
        accuracy_only = {'accuracy','intervals','area','sources','category_sources'}
        change_only = {'gainloss','transition','gain_uniform','loss_uniform'}
        current = self.chart.currentData(); self.chart.clear()
        for key,label in CHARTS:
            if (temporal and key in accuracy_only) or (not temporal and key in change_only): continue
            self.chart.addItem(label,key)
        index = self.chart.findData(current)
        self.chart.setCurrentIndex(max(0,index))

    def error(self, error):
        self.status.setText(str(getattr(error,'detail',error)))
        QMessageBox.warning(self,'Map Accuracy Toolkit',str(getattr(error,'detail',error)))

    def invalidate(self, *args):
        if self._loading: return
        self.result = None; self.result_data = None; self.plot_bytes = None; self._preview_pixmap = None
        self.metric_list.clear(); self.results_table.setRowCount(0); self.plot_preview.clear()
        self.comparison = None; self.comparison_table.setRowCount(0)
        self.status.setText('Changes pending — run analysis.')

    def _matrix_changed(self, item):
        if self._loading: return
        if item.column() == 0:
            for i in range(self.matrix.rowCount()):
                self.matrix.setHorizontalHeaderItem(i+2,QTableWidgetItem(self.matrix.item(i,0).text()))
        if item.column() != 1:
            self.records = []; self.reference_quality.set_records([]); self.record_count.setText('Matrix/class edit: paired records cleared; reimport before comparing.')
        self.provenance = dict(self.provenance, matrix_edited=True)
        self.invalidate(); self.populate_plan()

    def collect(self, validate=True):
        names, weights, matrix = [], [], []
        for i in range(self.matrix.rowCount()):
            names.append(self.matrix.item(i,0).text().strip())
            weights.append(float(self.matrix.item(i,1).text() or 0))
            matrix.append([float(self.matrix.item(i,j+2).text()) for j in range(self.matrix.rowCount())])
        data = dict(names=names,matrix=matrix,weights=weights,design=self.design.currentData(),mode=self.mode.currentData(),area=self.area.value() or None,reps=0 if self.mode.currentData()=='change' else self.reps.currentData())
        if data['design']=='record-strat':
            if data['mode']=='change':raise ValueError('Original-stratum estimation is for accuracy assessment, not temporal map comparison.')
            if not self.records:raise ValueError('Import paired observations with their original sampling-stratum IDs.')
            data.update(self.reference_quality.snapshot_original()); data['records']=copy.deepcopy(self.records)
            if data['reps']>1000:raise ValueError('Use at most 1,000 bootstrap replicates for original-stratum estimates.')
        if validate: engine.validate(engine.Data(**dict(data,design='srs' if data['design']=='record-strat' else data['design'])))
        return data

    def load_data(self, data, records=None, provenance=None):
        engine.validate(engine.Data(**dict(data,design='srs' if data.get('design')=='record-strat' else data.get('design','srs'))))
        self._loading = True
        try:
            self.mode.setCurrentIndex(max(0,self.mode.findData(data.get('mode','accuracy'))))
            self.design.setCurrentIndex(max(0,self.design.findData(data.get('design','srs'))))
            self.area.setValue(data.get('area') or 0)
            self.reps.setCurrentIndex(max(0,self.reps.findData(data.get('reps',0))))
            n = len(data['names']); self.matrix.setRowCount(n); self.matrix.setColumnCount(n+2)
            self.matrix.setHorizontalHeaderLabels(['Class','Population weight']+data['names'])
            for i,name in enumerate(data['names']):
                self.matrix.setItem(i,0,QTableWidgetItem(name)); self.matrix.setItem(i,1,QTableWidgetItem(str(data.get('weights',[0]*n)[i])))
                for j in range(n): self.matrix.setItem(i,j+2,QTableWidgetItem(str(data['matrix'][i][j])))
            self.matrix.resizeColumnsToContents(); self.focus.clear(); self.focus.addItems(data['names'])
            self.records = copy.deepcopy(records or []); self.provenance = copy.deepcopy(provenance or {'operation':'Manual matrix'})
            summary=[self.provenance.get('operation','Manual matrix')]
            if 'used' in self.provenance:summary.append(str(self.provenance['used'])+' observations retained')
            if 'skipped' in self.provenance:summary.append(str(self.provenance['skipped'])+' excluded')
            source=self.provenance.get('dataset',{})
            if source:summary.extend([source.get('title',''),source.get('licence','')])
            self.audit.setText(' · '.join(summary))
            self.record_count.setText('{0} retained paired records.'.format(len(self.records)))
            self.reference_quality.set_records(self.records)
            self.populate_plan()
        finally:
            self._loading = False
        self._mode_changed(); self.invalidate()

    def practice(self):
        if QMessageBox.question(self,'Load teaching example','Replace the current inputs with the Forest/Crop teaching matrix? Export or save any work first.') != QMessageBox.Yes: return
        self.load_data(copy.deepcopy(PRACTICE),[],{'operation':'Teaching example'})
        self.reference_quality.restore({'descriptive':False})

    def import_matrix(self):
        path,_ = QFileDialog.getOpenFileName(self,'Import labelled square matrix','','CSV (*.csv *.tsv *.txt)')
        if not path: return
        try:
            data = load_matrix(Path(path).read_text(encoding='utf-8-sig'))
            self.load_data(data,[],{'operation':'Matrix CSV','file':os.path.basename(path)}); self.reference_quality.restore({'descriptive':True})
        except Exception as error: self.error(error)

    def import_pairs(self):
        path,_ = QFileDialog.getOpenFileName(self,'Import paired observations','','CSV (*.csv *.tsv *.txt)')
        if not path: return
        try:
            data,records = load_pairs(Path(path).read_text(encoding='utf-8-sig'))
            self.load_data(data,records,{'operation':'Paired CSV','file':os.path.basename(path),'used':len(records)}); self.reference_quality.restore({'descriptive':True})
        except Exception as error: self.error(error)

    def import_attributes(self):
        try:
            data,records,audit = attribute_records(self.vector.currentLayer(),self.map_field.currentField(),self.ref_field.currentField(),self.model_field.currentField(),self.block_field.currentField(),self.selected.isChecked(),self.attribute_stratum.currentField())
            self.load_data(data,records,audit); self.reference_quality.restore({'descriptive':True})
        except Exception as error: self.error(error)

    def reset_matching(self, *args):
        self.map_labels={}; self.reference_labels={}; self.population_result=None

    def load_katanino(self):
        try:
            from qgis.core import QgsProject,QgsRasterLayer,QgsVectorLayer,QgsPalettedRasterRenderer
            folder=ROOT/'examples/katanino'
            source=json.loads((folder/'data_sources.json').read_text(encoding='utf-8'))
            project=QgsProject.instance()
            raster=next((l for l in project.mapLayers().values() if l.source()==str(folder/'KAT_2020.tif')),None)
            points=next((l for l in project.mapLayers().values() if l.source()==str(folder/'KAT_validation_samples.shp')),None)
            if raster is None:
                raster=QgsRasterLayer(str(folder/'KAT_2020.tif'),'Katanino 2020 classified map')
                from qgis.PyQt.QtGui import QColor
                classes=[QgsPalettedRasterRenderer.Class(0,QColor('#e8e1d5'),'0 (meaning not confirmed)'),QgsPalettedRasterRenderer.Class(1,QColor('#008b84'),'Forest'),QgsPalettedRasterRenderer.Class(2,QColor('#d99c68'),'Non-forest')]
                raster.setRenderer(QgsPalettedRasterRenderer(raster.dataProvider(),1,classes)); project.addMapLayer(raster)
            if points is None:
                points=QgsVectorLayer(str(folder/'KAT_validation_samples.shp'),'Katanino validation points','ogr'); project.addMapLayer(points)
            if not raster.isValid() or not points.isValid(): raise ValueError('The bundled Katanino files could not be opened.')
            self.raster.setLayer(raster); self.points.setLayer(points); self.raster_ref.setField('new_label'); self.band.setValue(1); self.raster_selected.setChecked(False)
            self.map_labels={'1':'Forest','2':'Non-forest'}; self.reference_labels=dict(self.map_labels)
            data,records,audit=raster_records(points,'new_label',raster,1,map_labels=self.map_labels,reference_labels=self.reference_labels)
            audit['dataset']=source
            self.load_data(data,records,audit); self.reference_quality.restore({'descriptive':True,'mapDate':'2020','referenceDate':'Not confirmed','interpretationUnit':'Not confirmed','reviewNotes':'Published validation labels; source sampling design and independence not established. Raw-count benchmark only. Source raster code 0 is not declared NoData and must not be silently omitted from population counts.'})
            self.tabs.setCurrentWidget(self.input_page);self.run_analysis()
        except Exception as error: self.error(error)

    def configure_class_matching(self):
        try:
            _,records,_=raster_records(self.points.currentLayer(),self.raster_ref.currentField(),self.raster.currentLayer(),self.band.value(),self.raster_block.currentField(),self.raster_selected.isChecked())
            dialog=QDialog(self); dialog.setWindowTitle('Match map and reference class codes'); dialog.resize(640,500)
            layout=QVBoxLayout(dialog); explanation=QLabel('Assign the same common name to equivalent classes. Raw codes are retained. Several raw codes can share a common class name. Source layers are not edited.'); explanation.setWordWrap(True); layout.addWidget(explanation)
            table=QTableWidget(); table.setColumnCount(3); table.setHorizontalHeaderLabels(['Source','Raw code','Common class name'])
            rows=[('Map',code,self.map_labels.get(code,code)) for code in sorted(set(r['map_code'] for r in records))]+[('Reference',code,self.reference_labels.get(code,code)) for code in sorted(set(r['reference_code'] for r in records))]
            table.setRowCount(len(rows))
            for i,(kind,code,name) in enumerate(rows):
                table.setItem(i,0,readonly(kind)); table.setItem(i,1,readonly(code)); table.setItem(i,2,QTableWidgetItem(name))
            table.resizeColumnsToContents(); layout.addWidget(table)
            buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
            if dialog.exec_()!=QDialog.Accepted:return
            maps={}; refs={}
            for i,(kind,code,_) in enumerate(rows):
                name=table.item(i,2).text().strip()
                if not name:raise ValueError('Every class code needs a nonempty common name.')
                (maps if kind=='Map' else refs)[code]=name
            match_records(records,maps,refs)
            self.map_labels=maps; self.reference_labels=refs; self.map_preview.mark_dirty()
            self.status.setText('Class matching saved. Sample the raster again to apply it to the confusion matrix.')
        except Exception as error: self.error(error)

    def calculate_population(self):
        progress=QProgressDialog('Counting every valid full-resolution raster pixel…','Cancel',0,100,self); progress.setWindowModality(Qt.WindowModal); progress.setMinimumDuration(100)
        def feedback(done,total):
            progress.setValue(int(100*done/max(1,total))); QApplication.processEvents(); return not progress.wasCanceled()
        try:
            result=raster_population(self.raster.currentLayer(),self.band.value(),feedback)
            self.population_result=result
            self.provenance=dict(self.provenance,population_count=result)
            dialog=QDialog(self); dialog.setWindowTitle('Full-raster population pixel counts'); dialog.resize(600,450)
            layout=QVBoxLayout(dialog); note=QLabel(str(result['valid_pixels'])+' valid pixels; '+str(result['excluded_pixels'])+' excluded. '+result['warning']); note.setWordWrap(True); layout.addWidget(note)
            table=QTableWidget(); table.setColumnCount(3); table.setHorizontalHeaderLabels(['Raw map code','Common class name','Valid pixels']); table.setRowCount(len(result['counts']))
            for i,(code,n) in enumerate(sorted(result['counts'].items())):
                for j,value in enumerate([code,self.map_labels.get(code,code),n]):table.setItem(i,j,readonly(value))
            table.resizeColumnsToContents(); layout.addWidget(table)
            buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel); buttons.button(QDialogButtonBox.Ok).setText('Apply weights to current matrix'); buttons.button(QDialogButtonBox.Cancel).setText('Keep counts only'); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
            if dialog.exec_()!=QDialog.Accepted:
                self.status.setText('Full-raster population counts retained in the processing history; matrix weights and design are unchanged.'); return
            data=self.collect(validate=False)
            if data['design']=='record-strat':raise ValueError('These are current map-class pixel counts. Enter original-stratum population sizes on Reference quality instead; they cannot be replaced by current map classes.')
            weights=matched_population(result['counts'],self.map_labels,data['names'])
            data['weights']=weights
            history=dict(self.provenance,population_count=result,class_matching={'map':self.map_labels,'reference':self.reference_labels})
            self.load_data(data,self.records,history)
            self.status.setText('Full-raster pixel populations applied; sampling design is unchanged. Use these weights only if mapped classes were the original sampling strata. Pixel counts are not physical areas.')
        except Exception as error:
            self.status.setText(str(error))
            if 'cancelled' not in str(error).lower(): self.error(error)
        finally:progress.close()

    def export_pairs(self):
        if not self.records: self.status.setText('Import or sample paired observations first.'); return
        path,_=QFileDialog.getSaveFileName(self,'Export paired observations','map_accuracy_paired_samples.csv','CSV (*.csv)')
        if path:
            keys=['map_class','ref_class']+sorted(set(k for r in self.records for k in r)-{'map_class','ref_class'})
            write_csv(path,keys,[[r.get(k,'') for k in keys] for r in self.records])

    def import_raster(self):
        try:
            data,records,audit = raster_records(self.points.currentLayer(),self.raster_ref.currentField(),self.raster.currentLayer(),self.band.value(),self.raster_block.currentField(),self.raster_selected.isChecked(),self.map_labels,self.reference_labels,self.raster_stratum.currentField())
            if self.raster.currentLayer().source()==str(ROOT/'examples/katanino/KAT_2020.tif'): audit['dataset']=json.loads((ROOT/'examples/katanino/data_sources.json').read_text(encoding='utf-8'))
            self.load_data(data,records,audit)
            self.reference_quality.restore({'descriptive':True});self.tabs.setCurrentWidget(self.input_page)
        except Exception as error: self.error(error)

    def add_class(self):
        try:
            data = self.collect(); n=len(data['names']); name,ok=QInputDialog.getText(self,'Add class','Unique class name:')
            if not ok or not name.strip(): return
            data['names'].append(name.strip()); data['matrix']=[row+[0] for row in data['matrix']]+[[0]*(n+1)]; data['weights'].append(0)
            self.load_data(data,[],{'operation':'Added class'})
        except Exception as error: self.error(error)

    def remove_class(self):
        index = self.matrix.currentRow()
        if index < 0 or self.matrix.rowCount() <= 2: self.status.setText('Select a row; at least two classes must remain.'); return
        try:
            data=self.collect(); keep=[i for i in range(len(data['names'])) if i!=index]
            data.update(names=[data['names'][i] for i in keep],matrix=[[data['matrix'][i][j] for j in keep] for i in keep],weights=[data['weights'][i] for i in keep],design='srs',area=None)
            self.load_data(data,[],{'operation':'Removed class; weighting reset to unweighted'})
        except Exception as error: self.error(error)

    def transpose(self):
        try:
            data=self.collect()
            if data['design']=='strat': raise ValueError('Switch to unweighted design before transposing; map-class stratum weights cannot be transposed.')
            data['matrix']=[list(row) for row in zip(*data['matrix'])]
            self.load_data(data,[],{'operation':'Transposed input'})
        except Exception as error: self.error(error)

    def _submit(self, description, operation, finished):
        if self._task is not None: self.status.setText('A task is already running. Wait or cancel it.'); return
        self.run_button.setEnabled(False); self.cancel.setEnabled(True); self.tabs.setEnabled(False);
        for control in (self.tab_selector,self.mode,self.design,self.area,self.units,self.reps): control.setEnabled(False)
        self.progress.show(); self.status.setText(description)
        # QGIS/Qt objects remain on the GUI thread. Workers see only copied Python values.
        def work(task):
            if task.isCanceled(): return None
            result = operation()
            return None if task.isCanceled() else result
        def done(exception,result=None):
            if self._disposed: return
            was_cancelled = self._task is not None and self._task.isCanceled()
            self._task=None; self.run_button.setEnabled(True); self.cancel.setEnabled(False); self.tabs.setEnabled(True); self.progress.hide()
            for control in (self.tab_selector,self.mode,self.design,self.area,self.units,self.reps): control.setEnabled(True)
            self.reps.setEnabled(self.mode.currentData() != 'change' and not self.reference_quality.descriptive.isChecked())
            if was_cancelled: self.status.setText('Task cancelled; no results applied.')
            elif exception is not None: self.error(exception)
            elif result is None: self.status.setText('Task cancelled; no results applied.')
            else:
                try: finished(result)
                except Exception as error: self.error(error)
        self._task=QgsTask.fromFunction(description,work,on_finished=done)
        QgsApplication.taskManager().addTask(self._task)

    def cancel_task(self):
        if self._task is not None:
            self._task.cancel(); self.status.setText('Cancelling after the current calculation step…')

    def dispose(self):
        self._disposed=True
        if self._task is not None: self._task.cancel()
        self.map_preview.dispose()

    def run_analysis(self):
        try: data=self.collect()
        except Exception as error: self.error(error); return
        snapshot=copy.deepcopy(data)
        descriptive=self.reference_quality.descriptive.isChecked(); quality=self.reference_quality.snapshot()
        self._submit('Calculating metrics…',lambda:self.compute_assessment(snapshot,descriptive,quality),lambda result:self.apply_result(data,result))

    @staticmethod
    def compute_assessment(data, descriptive=False, quality=None):
        request=dict(data,reps=0 if descriptive else data.get('reps',0))
        result=assessment.compute(assessment.RecordInput(**request)) if data.get('design')=='record-strat' else engine.compute(engine.Data(**request))
        if descriptive:
            result['class_ci']={}; result['overall_ci']={}; result['interval_method']='not available for the declared sampling design'
            result['warnings'].append('Descriptive sample results: population sampling design is not established; population confidence intervals are suppressed.')
        if quality is not None:
            from .reference_quality import SCHEMA
            issues=[c['label'] for c in SCHEMA['checks'] if quality.get(c['id'])=='Issue identified']
            pending=[c['label'] for c in SCHEMA['checks'] if quality.get(c['id'],'Not checked')=='Not checked']
            if issues:result['warnings'].append('Unresolved reference-quality issues: '+', '.join(issues)+'.')
            if pending:result['warnings'].append('Reference quality not yet reviewed: '+', '.join(pending)+'.')
        return result

    def apply_result(self, data, result):
        self.result=result; self.result_data=copy.deepcopy(data)
        self.metric_list.blockSignals(True); self.metric_list.clear()
        for name in dict.fromkeys(list(result['overall'])+list(result['class_metrics'])):
            item=QListWidgetItem(name); item.setFlags(item.flags() | Qt.ItemIsUserCheckable); item.setCheckState(CHECKED); item.setToolTip('Double-click for formula and reference'); self.metric_list.addItem(item)
        self.metric_list.blockSignals(False); self.populate_results()
        self.warning_text.setText('\n'.join(result['warnings'])); self.warning_text.setVisible(bool(result['warnings']))
        headline=result['overall'].get('Overall accuracy',result['overall'].get('Persistence'))
        self.status.setText('Analysis ready · N={0} · {1}={2:.2f}%'.format(int(result['samples']),'Persistence' if data['mode']=='change' else 'OA',headline*100))
        self.focus.clear(); self.focus.addItems(data['names'])

    def selected_metrics(self):
        return [self.metric_list.item(i).text() for i in range(self.metric_list.count()) if self.metric_list.item(i).checkState()==CHECKED]

    def select_metrics(self, selected):
        self.metric_list.blockSignals(True)
        for i in range(self.metric_list.count()): self.metric_list.item(i).setCheckState(CHECKED if selected else UNCHECKED)
        self.metric_list.blockSignals(False); self.populate_results()

    def info_button(self, metric):
        button=QPushButton(); button.setIcon(QIcon(str(ROOT/'info.svg'))); button.setFixedSize(28,26); button.setAccessibleName('How '+metric+' is calculated'); button.setToolTip('How '+metric+' is calculated')
        button.clicked.connect(lambda checked=False,key=metric:self.show_metric_help(key)); return button

    def populate_results(self, *args):
        if self.result is None: return
        rows=metric_rows(self.result,self.result_data['names'],self.selected_metrics()); self.results_table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            self.results_table.setCellWidget(i,0,self.info_button(row[0]))
            for j,value in enumerate(row): self.results_table.setItem(i,j+1,readonly(number(value) if j>=2 else value))
        self.results_table.resizeColumnsToContents()

    def selected_metric_help(self):
        item=self.metric_list.currentItem()
        self.show_metric_help(item.text() if item else 'Confidence intervals')

    def show_metric_help(self, name):
        import re
        base=re.sub(r'^Model [AB] — ','',name)
        base={'model_a':'Overall accuracy','model_b':'Overall accuracy'}.get(base,base)
        entry=self.help_data['definitions'].get(base)
        if not entry: return
        dialog=QDialog(self); dialog.setWindowTitle(name+' — formula and reference'); dialog.resize(720,650); layout=QVBoxLayout(dialog)
        browser=QTextBrowser(); browser.setOpenExternalLinks(True)
        formula=entry['formula']+('\nClass: '+entry['classFormula'] if entry.get('classFormula') else '')
        text='<h2>'+html.escape(name)+'</h2><p>'+html.escape(entry['description'])+'</p><pre>'+html.escape(formula)+'</pre><p>'+html.escape(entry['notes'])+'</p><h3>Symbols</h3><p>pᵢⱼ=nᵢⱼ/N (unweighted), or Wᵢnᵢⱼ/rᵢ (stratified). N is total observations; rᵢ is a row sample count; Wᵢ is mapped population share. Rᵢ and Cᵢ sum the joint proportions by row/column; Dᵢ=pᵢᵢ. OA is the diagonal sum. A is total area. qᵢ/eᵢ/sᵢ are class quantity/exchange/shift. Macro means omit undefined classes.</p>'
        if name.startswith('Model ') or name in ('model_a','model_b'): text+='<p>Model-comparison estimates are unweighted and use the imported paired records.</p>'
        text+='<p>Map Accuracy Toolkit · by SYNTHIA · Beta · <a href="'+CONTACT_URL+'">'+CONTACT+'</a></p><h3>References</h3><ul>'+''.join('<li><a href="'+html.escape(self.help_data['references'][key]['url'])+'">'+html.escape(self.help_data['references'][key]['title'])+'</a></li>' for key in entry['refs'])+'</ul><p><a href="'+QUrl.fromLocalFile(str(ROOT/'help/index.html')).toString()+'">Open the full offline guide, including interval and variance formulas</a></p>'
        browser.setHtml(text); layout.addWidget(browser)
        close=QDialogButtonBox(QDialogButtonBox.Close); close.rejected.connect(dialog.reject); layout.addWidget(close); dialog.exec_()

    def invalidate_profile_preview(self, *args):
        if self.chart.currentData() != 'accuracy': return
        self.plot_bytes=None;self._preview_pixmap=None
        self.plot_preview.clear();self.plot_preview.setText('Interval setting changed — generate the Accuracy profile again.')

    def render_plot(self, fmt='png', save=False):
        if self.result is None: self.status.setText('Run analysis before generating a figure.'); return
        destination=None
        if save:
            destination,_=QFileDialog.getSaveFileName(self,'Export 300 dpi figure',self.chart.currentData()+('_300dpi.jpg' if fmt=='jpeg' else '_300dpi.png'),'JPEG (*.jpg)' if fmt=='jpeg' else 'PNG (*.png)')
            if not destination: return
        payload=dict(self.result_data,chart=self.chart.currentData(),palette=self.palette.currentText(),fmt=fmt,width=self.fig_width.value(),height=self.fig_height.value(),font=self.fig_font.value(),focus=max(0,self.focus.currentIndex()),show_intervals=self.show_intervals.isChecked())
        analysis=copy.deepcopy(self.result) if self.reference_quality.descriptive.isChecked() or self.result_data.get('design')=='record-strat' else None
        def complete(blob):
            if destination:
                Path(destination).write_bytes(blob); self.status.setText('Figure exported: '+destination)
            else:
                if payload['chart']=='accuracy' and payload['show_intervals']!=self.show_intervals.isChecked(): return
                self.plot_bytes=blob; pixmap=QPixmap(); pixmap.loadFromData(blob); self._preview_pixmap=pixmap; self.fit_plot(); self.status.setText('Figure preview ready; exports retain the full 300 dpi size.')
        self._submit('Rendering Matplotlib figure…',lambda:engine.plot(engine.Plot(**dict(payload,design='srs' if payload['design']=='record-strat' else payload['design'])),analysis).body,complete)

    def fit_plot(self):
        if self._disposed or self._preview_pixmap is None: return
        viewport=self.plot_scroll.viewport().size()
        self.plot_preview.setPixmap(self._preview_pixmap.scaled(max(100,viewport.width()-16),max(100,viewport.height()-16),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self,'_preview_pixmap'): QTimer.singleShot(0,self.fit_plot)

    def populate_plan(self):
        previous=self._loading; self._loading=True
        try:
            count=self.matrix.rowCount(); self.plan_table.setRowCount(count)
            for i in range(count):
                self.plan_table.setItem(i,0,readonly(self.matrix.item(i,0).text()))
                self.plan_table.setItem(i,1,QTableWidgetItem(self.matrix.item(i,1).text()))
                self.plan_table.setItem(i,2,QTableWidgetItem('0.8'))
                self.plan_table.setItem(i,3,readonly('—'))
            self.plan_table.resizeColumnsToContents(); self.plan=None
        finally: self._loading=previous

    def invalidate_plan(self, *args):
        if self._loading: return
        self.plan=None; self.plan_result.setText('Planning settings changed — recalculate.')
        self._loading=True
        try:
            for i in range(self.plan_table.rowCount()): self.plan_table.setItem(i,3,readonly('—'))
        finally: self._loading=False

    def run_plan(self):
        try:
            count=self.plan_table.rowCount()
            data=dict(names=[self.plan_table.item(i,0).text() for i in range(count)],weights=[float(self.plan_table.item(i,1).text()) for i in range(count)],anticipated=[float(self.plan_table.item(i,2).text()) for i in range(count)],target=self.target.value(),minimum=self.minimum.value(),allocation=self.allocation.currentData())
        except Exception as error: self.error(error); return
        def complete(result):
            self.plan=result; self._loading=True
            try:
                for i,value in enumerate(result['allocation']): self.plan_table.setItem(i,3,readonly(value))
            finally: self._loading=False
            self.plan_result.setText('Total n={0} · anticipated SE={1:.6f} · approximate 95% margin=±{2:.2f} percentage points. Independent within-stratum samples; no finite-population correction.'.format(result['total'],result['se'],result['margin']*100)); self.status.setText('Sample plan ready.')
        self._submit('Planning sample allocation…',lambda:engine.plan(engine.Plan(**data)),complete)

    def run_compare(self):
        if self.mode.currentData()=='change': self.status.setText('Switch to accuracy mode for model comparison.'); return
        if not self.records: self.status.setText('Import paired records before comparing models.'); return
        if self.design.currentData()!='srs': self.status.setText('Paired comparison is currently unweighted. Use an appropriate design-aware comparison for stratified assessments.'); return
        records=copy.deepcopy(self.records)
        def complete(result):
            self.comparison=result; self.comparison_table.setRowCount(len(result))
            for i,(key,value) in enumerate(result.items()):
                self.comparison_table.setCellWidget(i,0,self.info_button(key)); self.comparison_table.setItem(i,1,readonly(key))
                text=' – '.join(number(x) for x in value) if isinstance(value,list) else number(value) if isinstance(value,(float,int)) else str(value)
                self.comparison_table.setItem(i,2,readonly(text))
            self.comparison_table.resizeColumnsToContents(); self.status.setText('Paired comparison ready; estimates are unweighted.')
        self._submit('Calculating paired / block comparison…',lambda:engine.compare(engine.Records(records=records,reps=1000)),complete)

    def export_matrix(self):
        try:
            data=self.collect(); path,_=QFileDialog.getSaveFileName(self,'Export matrix','matrix.csv','CSV (*.csv)')
            if path: write_csv(path,['']+data['names'],[[name]+data['matrix'][i] for i,name in enumerate(data['names'])])
        except Exception as error: self.error(error)

    def export_metrics(self):
        if self.result is None: self.status.setText('Run analysis before exporting results.'); return
        path,_=QFileDialog.getSaveFileName(self,'Export selected metrics','accuracy_metrics.csv','CSV (*.csv)')
        if path:
            try: write_csv(path,['Metric','Class','Estimate','CI lower','CI upper'],metric_rows(self.result,self.result_data['names'],self.selected_metrics()))
            except Exception as error: self.error(error)

    def report_payload(self):
        return {'plugin_version':VERSION,'brand':BRAND['name'],'byline':BRAND['byline'],'release':RELEASE,'contact':CONTACT,'data':self.result_data,'units':self.units.text(),'data_sources_and_processing_history':dict(self.provenance,reference_quality=self.reference_quality.snapshot()),'selected_metrics':self.selected_metrics(),'results':self.result}

    def export_json(self):
        if self.result is None: self.status.setText('Run analysis before exporting results.'); return
        path,_=QFileDialog.getSaveFileName(self,'Export full result JSON','accuracy_results.json','JSON (*.json)')
        if path:
            try: Path(path).write_text(json.dumps(self.report_payload(),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
            except Exception as error: self.error(error)

    def export_html(self):
        if self.result is None: self.status.setText('Run analysis before exporting results.'); return
        path,_=QFileDialog.getSaveFileName(self,'Export HTML report','accuracy_report.html','HTML (*.html)')
        if path:
            try: Path(path).write_text(html_report(self.result_data,self.result,dict(self.provenance,area_units=self.units.text(),reference_quality=self.reference_quality.snapshot()),self.selected_metrics()),encoding='utf-8')
            except Exception as error: self.error(error)

    def export_plan(self):
        if self.plan is None: self.status.setText('Calculate a sample plan first.'); return
        path,_=QFileDialog.getSaveFileName(self,'Export sample plan','sample_plan.csv','CSV (*.csv)')
        if path:
            try: write_csv(path,['Class','Population weight','Anticipated user accuracy','Recommended n'],[[self.plan_table.item(i,j).text() for j in range(4)] for i in range(self.plan_table.rowCount())])
            except Exception as error: self.error(error)

    def export_comparison(self):
        if self.comparison is None: self.status.setText('Run a paired comparison first.'); return
        path,_=QFileDialog.getSaveFileName(self,'Export paired comparison','model_comparison.csv','CSV (*.csv)')
        if path:
            try: write_csv(path,['Statistic','Value'],[[key,json.dumps(value,ensure_ascii=False)] for key,value in self.comparison.items()])
            except Exception as error: self.error(error)

    def save_session(self):
        try:
            data=self.collect(); path,_=QFileDialog.getSaveFileName(self,'Save session','map_accuracy_session.json','JSON (*.json)')
            if path: Path(path).write_text(json.dumps({'format':'map-accuracy-qgis-1','data':data,'records':self.records,'data_sources_and_processing_history':dict(self.provenance,reference_quality=self.reference_quality.snapshot()),'units':self.units.text(),'map_preview':self.map_preview.snapshot(),'reference_quality':self.reference_quality.snapshot(),'class_matching':{'map':self.map_labels,'reference':self.reference_labels},'raster_stratum_field':self.raster_stratum.currentField(),'raster_block_field':self.raster_block.currentField()},ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        except Exception as error: self.error(error)

    def load_session(self):
        path,_=QFileDialog.getOpenFileName(self,'Restore session','','JSON (*.json)')
        if not path: return
        try:
            payload=json.loads(Path(path).read_text(encoding='utf-8'))
            if payload.get('format')!='map-accuracy-qgis-1': raise ValueError('This file is not a Map Accuracy Toolkit QGIS session.')
            data=payload['data']; records=payload.get('records',[])
            if records:
                from .records import from_records
                paired,_=from_records(records)
                if paired['names']!=data['names'] or paired['matrix']!=data['matrix']: raise ValueError('Session paired records do not match the stored matrix.')
            self.load_data(data,records,payload.get('data_sources_and_processing_history',payload.get('provenance',{}))); self.units.setText(payload.get('units','ha'))
            state=payload.get('map_preview')
            if state:
                from qgis.core import QgsProject
                sources=state.get('sources',{})
                raster=QgsProject.instance().mapLayer(sources.get('raster','') or '')
                points=QgsProject.instance().mapLayer(sources.get('points','') or '')
                self.raster.setLayer(raster)
                self.points.setLayer(points)
                self.raster_ref.setField(sources.get('reference_field',''))
                self.raster_stratum.setField(payload.get('raster_stratum_field','')); self.raster_block.setField(payload.get('raster_block_field',''))
                self.band.setValue(int(sources.get('band',1))); self.raster_selected.setChecked(sources.get('selected_only',False))
                self.map_labels=payload.get('class_matching',{}).get('map',{}); self.reference_labels=payload.get('class_matching',{}).get('reference',{})
                self.map_preview.restore(state)
            self.reference_quality.restore(payload.get('reference_quality',{}))
        except Exception as error: self.error(error)
