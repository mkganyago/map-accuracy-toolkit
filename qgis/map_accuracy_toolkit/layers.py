"""QGIS layer adapters. Called on the GUI thread, never inside a worker task."""
import math
from .records import from_records, label

def _value(feature, field):
    from qgis.core import NULL
    value = feature[field]
    return '' if value is None or value == NULL else label(value)

def attribute_records(layer, map_field, reference_field, model_field='', block_field='', selected=False):
    if layer is None or not layer.isValid():
        raise ValueError('Choose a valid vector layer.')
    fields = [map_field, reference_field] + [key for key in (model_field,block_field) if key]
    if any(layer.fields().indexFromName(key) < 0 for key in fields):
        raise ValueError('Choose existing map and reference fields.')
    source = layer.getSelectedFeatures() if selected else layer.getFeatures()
    records, skipped = [], 0
    for feature in source:
        row = {'map_class':_value(feature,map_field),'ref_class':_value(feature,reference_field)}
        if not all(row.values()):
            skipped += 1
            continue
        if model_field:
            row['model_b'] = _value(feature,model_field)
            if not row['model_b']:
                skipped += 1
                continue
        if block_field:
            row['block_id'] = _value(feature,block_field)
            if not row['block_id']:
                raise ValueError('A block field was selected but contains a missing value. Fix the field or choose no blocks.')
        records.append(row)
    data, records = from_records(records)
    return data, records, {'used':len(records),'skipped':skipped,'source':layer.name(),'operation':'Attribute pairs','selected_only':selected}

def raster_records(points, reference_field, raster, band=1, block_field='', selected=False):
    from qgis.core import QgsCoordinateTransform, QgsProject, QgsWkbTypes, QgsPointXY
    if points is None or not points.isValid() or points.geometryType() != QgsWkbTypes.PointGeometry:
        raise ValueError('Choose a reference point layer, not polygons or lines.')
    if raster is None or not raster.isValid() or not 1 <= band <= raster.bandCount():
        raise ValueError('Choose a valid categorical raster and band.')
    if points.fields().indexFromName(reference_field) < 0:
        raise ValueError('Choose a reference class field.')
    if block_field and points.fields().indexFromName(block_field) < 0:
        raise ValueError('The selected block field no longer exists.')
    if not points.crs().isValid() or not raster.crs().isValid():
        raise ValueError('Both layers need a defined, valid CRS before sampling.')
    transform = QgsCoordinateTransform(points.crs(), raster.crs(), QgsProject.instance())
    provider = raster.dataProvider()
    records, skipped = [], 0
    source = points.getSelectedFeatures() if selected else points.getFeatures()
    for feature in source:
        reference = _value(feature,reference_field)
        geometry = feature.geometry()
        if not reference or geometry.isNull() or geometry.isEmpty():
            skipped += 1
            continue
        if geometry.isMultipart():
            raise ValueError('Use single-point reference geometries; multipart points are not sampled.')
        point = transform.transform(QgsPointXY(geometry.asPoint()))
        value, ok = provider.sample(point,band)
        if not ok or not math.isfinite(value):
            skipped += 1
            continue
        # Source/user NoData may be returned as a finite numeric sentinel.
        if provider.sourceHasNoDataValue(band) and provider.useSourceNoDataValue(band) and value == provider.sourceNoDataValue(band):
            skipped += 1
            continue
        if any(interval.contains(value) for interval in provider.userNoDataValues(band)):
            skipped += 1
            continue
        if value != round(value):
            raise ValueError('The selected raster contains non-integer values. Use a categorical classification raster, not probabilities or continuous indices.')
        row = {'map_class':str(int(value)),'ref_class':reference}
        if block_field:
            row['block_id'] = _value(feature,block_field)
            if not row['block_id']:
                raise ValueError('A selected block field contains missing values.')
        records.append(row)
    data, records = from_records(records)
    return data, records, {'used':len(records),'skipped':skipped,'source':raster.name(),'reference_layer':points.name(),'band':band,'operation':'Raster sampled at reference points','selected_only':selected,'crs_transform':points.crs().authid()+' → '+raster.crs().authid()}
