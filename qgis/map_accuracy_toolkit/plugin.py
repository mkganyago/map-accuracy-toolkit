"""QGIS menu/toolbar entry; dependencies load only when the tool is opened."""
import os
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QIcon, QDesktopServices
from qgis.PyQt.QtWidgets import QAction, QMessageBox
from .disclaimer import DisclaimerAcceptance

class MapAccuracyPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.dialog = None
        self.action = None
        self.acceptance = DisclaimerAcceptance()

    def initGui(self):
        self.action = QAction(QIcon(os.path.join(os.path.dirname(__file__), 'icon.svg')), 'Map Accuracy Toolkit — Beta by SYNTHIA', self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu('&Map Accuracy Toolkit', self.action)
        self.iface.addToolBarIcon(self.action)

    def run(self):
        if not self.acceptance.ensure(self.iface.mainWindow()): return
        try:
            import importlib, re
            for name, minimum in [('numpy',(1,17)),('scipy',(1,3)),('matplotlib',(3,1))]:
                module=importlib.import_module(name)
                version=tuple(int(part) for part in re.findall(r'\d+',module.__version__)[:2])
                if version < minimum:
                    raise ImportError('{0} {1} is too old; need at least {2}.{3}'.format(name,module.__version__,minimum[0],minimum[1]))
            from .dialog import AccuracyDialog
            if self.dialog is None:
                self.dialog = AccuracyDialog(self.iface)
            self.dialog.show()
            self.dialog.raise_()
            self.dialog.activateWindow()
        except ImportError as error:
            QMessageBox.critical(self.iface.mainWindow(), 'Map Accuracy Toolkit dependencies',
                'A required Python library is missing from QGIS: {0}\n\nInstall NumPy >=1.17, SciPy >=1.3 and Matplotlib >=3.1 into the Python environment used by QGIS. Do not install into an unrelated system Python.\n\nSee the plugin README for QGIS 3.4/Python 3.6 instructions. Contact: spatial-analytics@synthia.co.za.'.format(error))

    def unload(self):
        if self.dialog is not None:
            self.dialog.dispose()
            self.dialog.close()
            self.dialog = None
        if self.action is not None:
            self.iface.removePluginMenu('&Map Accuracy Toolkit', self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.deleteLater()
            self.action = None
