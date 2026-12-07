"""Map Accuracy Toolkit QGIS plugin. GPL-3.0-or-later."""
def classFactory(iface):
    from .plugin import MapAccuracyPlugin
    return MapAccuracyPlugin(iface)
