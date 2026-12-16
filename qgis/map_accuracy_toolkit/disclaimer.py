"""Offline disclaimer, explicit acceptance and a persistent QGIS-profile record."""
import hashlib
import html
import json
from pathlib import Path
from qgis.PyQt.QtCore import Qt,QSettings,QDateTime
from qgis.PyQt.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QLabel,
    QTextBrowser,QPushButton,QFileDialog,QMessageBox,QApplication)

NOTICE=json.loads((Path(__file__).parent/'disclaimer.json').read_text(encoding='utf-8'))
VERSION=hashlib.sha256(json.dumps(NOTICE,ensure_ascii=False,sort_keys=True).encode('utf-8')).hexdigest()
SETTINGS_KEY='mapAccuracyToolkit/disclaimer/'
STYLE='QWidget{background:#fffaf2;color:#35271f;font-size:14px} QTextBrowser{background:white;border:1px solid #ddcbb8;padding:12px} QPushButton{padding:10px 16px;background:#f3e9dc;border:1px solid #ddcbb8;border-radius:5px} QPushButton:focus{border:2px solid #007b78}'

def plain_text():
    return NOTICE['title']+'\n\n'+NOTICE['summary']+'\n\n'+'\n\n'.join(s['title']+'\n\n'+s['text'] for s in NOTICE['sections'])+'\n'

def notice_html():
    escape=html.escape
    return '<style>body{font:14px sans-serif;color:#35271f}h3{color:#007b78}p{margin-top:8px;margin-bottom:14px}</style><p>'+escape(NOTICE['summary'])+'</p>'+''.join('<h3>'+escape(s['title'])+'</h3><p>'+escape(s['text'])+'</p>' for s in NOTICE['sections'])

class DisclaimerPage(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        layout=QVBoxLayout(self)
        heading=QLabel(NOTICE['title']);heading.setWordWrap(True);heading.setStyleSheet('font-size:20px;font-weight:bold;color:#007b78');layout.addWidget(heading)
        self.browser=QTextBrowser();self.browser.setAccessibleName(NOTICE['title']);self.browser.setHtml(notice_html());layout.addWidget(self.browser,1)
        row=QHBoxLayout();self.save_button=QPushButton('Save disclaimer text…');self.save_button.clicked.connect(self.save_text);row.addWidget(self.save_button);row.addStretch();layout.addLayout(row)
    def save_text(self):
        path,_=QFileDialog.getSaveFileName(self,'Save disclaimer','map_accuracy_disclaimer.txt','Text (*.txt)')
        if path:
            try:Path(path).write_text(plain_text(),encoding='utf-8')
            except OSError as error:QMessageBox.warning(self,'Could not save disclaimer',str(error))

class DisclaimerDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent);self.setWindowTitle(NOTICE['title']);self.setModal(True);self.resize(780,700);self.setStyleSheet(STYLE)
        layout=QVBoxLayout(self)
        brand=QLabel('Map Accuracy Toolkit · Beta by SYNTHIA');brand.setStyleSheet('font-weight:bold;color:#007b78');layout.addWidget(brand)
        intro=QLabel('Please read and accept this disclaimer before using the QGIS toolkit.');intro.setWordWrap(True);layout.addWidget(intro)
        self.page=DisclaimerPage(self);layout.addWidget(self.page,1)
        note=QLabel('Acceptance is remembered in this QGIS profile. The full notice remains available in the Disclaimer tab after Tutorial & references.');note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout();row.addStretch()
        self.close_button=QPushButton('Close');self.close_button.setAutoDefault(False);self.close_button.clicked.connect(self.reject);row.addWidget(self.close_button)
        self.accept_button=QPushButton('I have read and accept');self.accept_button.setAutoDefault(False);self.accept_button.setStyleSheet('background:#a74627;color:white;font-weight:bold');self.accept_button.clicked.connect(self.accept);row.addWidget(self.accept_button);layout.addLayout(row)
        geometry=QApplication.desktop().availableGeometry(parent) if parent is not None else QApplication.desktop().availableGeometry()
        self.resize(min(780,int(geometry.width()*.9)),min(700,int(geometry.height()*.9)))
        self.page.browser.setFocus(Qt.OtherFocusReason)

class DisclaimerAcceptance:
    def __init__(self,settings=None):
        self.settings=QSettings() if settings is None else settings
        self.accepted_version=None
    def ensure(self,parent=None):
        if self.accepted_version==VERSION or self.settings.value(SETTINGS_KEY+'version','')==VERSION:return True
        if DisclaimerDialog(parent).exec_()!=QDialog.Accepted:return False
        self.accepted_version=VERSION
        self.settings.setValue(SETTINGS_KEY+'version',VERSION)
        self.settings.setValue(SETTINGS_KEY+'acceptedAt',QDateTime.currentDateTimeUtc().toString(Qt.ISODate))
        self.settings.sync()
        # If settings cannot be written, the in-memory record still covers this visit.
        return True
