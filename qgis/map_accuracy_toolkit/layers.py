"""QGIS layer adapters. Called on the GUI thread, never inside a worker task."""
import math
from .records import from_records, label

def _value(feature, field):
    from qgis.core import NULL
    value = feature[field]
    return '' if value is None or value == NULL else label(value)

def attribute_records(layer, map_field, reference_field, model_field='', block_field='', selected=False, stratum_field=''):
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
        if stratum_field:
            row['stratum']=_value(feature,stratum_field)
            if not row['stratum']:raise ValueError('An original sampling-stratum field has missing labels.')
            if layer.fields().indexFromName('stratum_population')>=0:row['stratum_population']=_value(feature,'stratum_population')
        if block_field:
            row['block_id'] = _value(feature,block_field)
            if not row['block_id']:
                raise ValueError('A block field was selected but contains a missing value. Fix the field or choose no blocks.')
        records.append(row)
    data, records = from_records(records)
    return data, records, {'used':len(records),'skipped':skipped,'source':layer.name(),'operation':'Attribute pairs','selected_only':selected}

def raster_records(points, reference_field, raster, band=1, block_field='', selected=False, map_labels=None, reference_labels=None, stratum_field=''):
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
        row = {'map_class':str(int(value)),'ref_class':reference,'map_code':str(int(value)),'reference_code':reference,'source_id':str(feature.id())}
        if stratum_field:
            row['stratum']=_value(feature,stratum_field)
            if not row['stratum']:raise ValueError('An original sampling-stratum field has missing labels.')
            if points.fields().indexFromName('stratum_population')>=0:row['stratum_population']=_value(feature,'stratum_population')
        if block_field:
            row['block_id'] = _value(feature,block_field)
            if not row['block_id']:
                raise ValueError('A selected block field contains missing values.')
        records.append(row)
    from .class_matching import match_records
    records=match_records(records,map_labels,reference_labels)
    data, records = from_records(records)
    return data, records, {'class_matching':{'map':map_labels or {},'reference':reference_labels or {}},'used':len(records),'skipped':skipped,'source':raster.name(),'reference_layer':points.name(),'band':band,'operation':'Raster sampled at reference points','selected_only':selected,'crs_transform':points.crs().authid()+' → '+raster.crs().authid()}

def raster_population(raster, band=1, progress=None):
    """Exact valid full-resolution pixel counts, with GDAL masks and QGIS NoData."""
    from osgeo import gdal
    import numpy as np
    if raster is None or not raster.isValid() or not 1<=band<=raster.bandCount():
        raise ValueError('Choose a valid classified raster and band.')
    dataset=gdal.Open(raster.source(),gdal.GA_ReadOnly)
    if dataset is None: raise ValueError('Population counting needs a GDAL-readable raster source; export this layer to a self-contained GeoTIFF.')
    provider=raster.dataProvider(); source=dataset.GetRasterBand(band)
    mask=source.GetMaskBand(); flags=source.GetMaskFlags()
    use_mask=not (flags & gdal.GMF_NODATA and not provider.useSourceNoDataValue(band))
    nodata=provider.sourceNoDataValue(band) if provider.sourceHasNoDataValue(band) and provider.useSourceNoDataValue(band) else None
    ranges=provider.userNoDataValues(band); counts={}; total=dataset.RasterXSize*dataset.RasterYSize; done=0
    try:
        for row in range(0,dataset.RasterYSize,512):
            for col in range(0,dataset.RasterXSize,512):
                if progress and progress(done,total) is False: raise ValueError('Population calculation cancelled; existing weights are unchanged.')
                w=min(512,dataset.RasterXSize-col); h=min(512,dataset.RasterYSize-row)
                data=source.ReadAsArray(col,row,w,h)
                if data is None: raise ValueError('Could not read a full-resolution raster window.')
                valid=np.isfinite(data)
                if use_mask: valid &= mask.ReadAsArray(col,row,w,h)>0
                if nodata is not None: valid &= data!=nodata
                values,frequency=np.unique(data[valid],return_counts=True)
                for value,n in zip(values,frequency):
                    if any(interval.contains(float(value)) for interval in ranges): continue
                    if value!=round(float(value)): raise ValueError('The chosen band has non-integer values; choose a categorical map.')
                    key=str(int(value)); counts[key]=counts.get(key,0)+int(n)
                if len(counts)>100: raise ValueError('More than 100 valid class codes were found; choose a categorical band.')
                done+=w*h
        if progress and progress(total,total) is False: raise ValueError('Population calculation cancelled; existing weights are unchanged.')
        if not counts: raise ValueError('No valid categorical pixels remain.')
        return {'counts':counts,'valid_pixels':sum(counts.values()),'excluded_pixels':total-sum(counts.values()),'total_pixels':total,
                'band':band,'source':raster.name(),'units':'valid pixels','extent':'entire raster, not the canvas view',
                'method':'Exact full-resolution GDAL window counts; masks, finite values and QGIS source/user NoData rules applied.',
                'warning':'Pixel counts are population weights only when sampling selected pixels from these strata. They do not prove the sampling design and are not physical land areas; geographic and unequal-area grids need suitable area weights for area inference.'}
    finally:
        source=None; mask=None; dataset=None
