"""Reference declarations and checklist shared with the web edition."""
import json
from qgis.PyQt.QtCore import Qt
from pathlib import Path
from qgis.PyQt.QtWidgets import QWidget,QVBoxLayout,QFormLayout,QComboBox,QLabel,QLineEdit,QCheckBox,QTableWidget
SCHEMA=json.loads((Path(__file__).parent/'reference_quality.json').read_text(encoding='utf-8'))
class ReferenceQuality(QWidget):
    def __init__(self, changed, parent=None):
        super().__init__(parent); self.changed=changed; self.checks={}; self.fields={}
        layout=QVBoxLayout(self)
        text=QLabel('Document reference quality and unresolved issues. Completing this checklist does not establish independence or a probability sampling design. These declarations are saved with the session and reports.'); text.setWordWrap(True); layout.addWidget(text)
        self.descriptive=QCheckBox('Descriptive sample results — population sampling design is not established')
        self.descriptive.toggled.connect(changed); layout.addWidget(self.descriptive)
        form=QFormLayout(); layout.addLayout(form)
        for entry in SCHEMA['fields']:
            widget=QLineEdit(); widget.setMaxLength(1000); widget.textChanged.connect(changed); self.fields[entry['id']]=widget; form.addRow(entry['label'],widget)
        for entry in SCHEMA['checks']:
            widget=QComboBox(); widget.addItems(SCHEMA['statuses']); widget.setToolTip(entry['help']); widget.currentIndexChanged.connect(changed); self.checks[entry['id']]=widget; form.addRow(entry['label'],widget)
        self.summary=QLabel(); self.summary.setWordWrap(True); layout.addWidget(self.summary); layout.addStretch()
        for widget in self.checks.values():widget.currentIndexChanged.connect(self.update_summary)
        self.update_summary()
        self._records=[]
        label=QLabel('Original sampling strata (used only with the original-stratum design). These may differ from mapped classes. Supply the full population size of every original stratum, not its reference sample count.'); label.setWordWrap(True); layout.addWidget(label)
        extra=QFormLayout(); self.stratum_field=QComboBox(); self.stratum_field.addItem('stratum'); self.block_field=QLineEdit()
        extra.addRow('Original stratum field in paired records',self.stratum_field); extra.addRow('Spatial block field (optional)',self.block_field); layout.addLayout(extra)
        self.population_table=QTableWidget(); self.population_table.setColumnCount(3); self.population_table.setHorizontalHeaderLabels(['Original stratum','Samples','Population size']); self.population_table.setMinimumHeight(180); layout.addWidget(self.population_table)
        self.stratum_field.currentIndexChanged.connect(lambda *args:(self.build_strata(),self.changed()))
        self.block_field.textChanged.connect(changed); self.population_table.itemChanged.connect(changed)
    def update_summary(self,*args):
        issue=[c['label'] for c in SCHEMA['checks'] if self.checks[c['id']].currentText()=='Issue identified']
        pending=[c['label'] for c in SCHEMA['checks'] if self.checks[c['id']].currentText()=='Not checked']
        self.summary.setText(('Issues: '+', '.join(issue)+'. ' if issue else '')+('Not yet reviewed: '+', '.join(pending)+'.' if pending else 'All checks reviewed; retain the supporting evidence.'))
    def snapshot(self):
        return dict([(k,w.currentText()) for k,w in self.checks.items()]+[(k,w.text()) for k,w in self.fields.items()]+[('descriptive',self.descriptive.isChecked()),('original_strata',self.snapshot_original())])
    def restore(self,state):
        for k,w in self.fields.items():w.setText(state.get(k,''))
        for k,w in self.checks.items():w.setCurrentIndex(max(0,w.findText(state.get(k,'Not checked'))))
        self.descriptive.setChecked(state.get('descriptive',False)); self.update_summary()
        original=state.get('original_strata',{}); name=original.get('stratum_field','stratum')
        if self.stratum_field.findText(name)<0:self.stratum_field.addItem(name)
        self.stratum_field.setCurrentIndex(self.stratum_field.findText(name)); self.block_field.setText(original.get('block_field','')); self.build_strata(original.get('populations',{}))

    def set_records(self,records):
        from qgis.PyQt.QtWidgets import QTableWidgetItem
        previous=self.snapshot_original().get('populations',{}) if getattr(self,'_records',[])==records else {}
        self._records=records
        current=self.stratum_field.currentText()
        self.stratum_field.blockSignals(True); self.stratum_field.clear()
        self.stratum_field.addItems(sorted(set(['stratum']+[k for r in records for k in r])))
        self.stratum_field.setCurrentIndex(max(0,self.stratum_field.findText(current)))
        self.stratum_field.blockSignals(False); self.build_strata(previous)

    def build_strata(self,populations=None):
        from qgis.PyQt.QtWidgets import QTableWidgetItem
        populations=populations or {}; field=self.stratum_field.currentText()
        counts={}
        for r in self._records:
            name=str(r.get(field,'')).strip()
            if name:counts[name]=counts.get(name,0)+1
        self.population_table.blockSignals(True); self.population_table.setRowCount(len(counts))
        for i,(name,count) in enumerate(sorted(counts.items())):
            for j,value in enumerate([name,count,populations.get(name,'')]):
                item=QTableWidgetItem(str(value))
                if j<2:item.setFlags(item.flags()&~Qt.ItemIsEditable)
                self.population_table.setItem(i,j,item)
        self.population_table.blockSignals(False); self.population_table.resizeColumnsToContents()

    def snapshot_original(self):
        return {'stratum_field':self.stratum_field.currentText(),'block_field':self.block_field.text().strip(),
                'populations':{self.population_table.item(i,0).text():self.population_table.item(i,2).text().strip() for i in range(self.population_table.rowCount())}}
