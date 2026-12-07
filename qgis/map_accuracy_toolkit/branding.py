"""Shared, local SYNTHIA brand assets; compatible with Python 3.6."""
import base64
import configparser
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BRAND=json.loads((ROOT/'branding/brand.json').read_text(encoding='utf-8'))
CONTACT=BRAND['contact']
CONTACT_URL='mailto:'+CONTACT
RELEASE=BRAND['release']
metadata=configparser.ConfigParser();metadata.read(str(ROOT/'metadata.txt'),encoding='utf-8')
VERSION=metadata['general']['version']

def report_brand_header():
    image=base64.b64encode((ROOT/'branding'/BRAND['logoFile']).read_bytes()).decode('ascii')
    return '<div style="max-width:560px"><svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="65 190 2050 345" role="img" aria-label="Map Accuracy Toolkit by SYNTHIA" style="width:100%;height:auto"><image width="2172" height="724" xlink:href="data:image/png;base64,'+image+'"/></svg></div><p style="color:#007b78">Beta · QGIS '+VERSION+' · <a href="'+CONTACT_URL+'">'+CONTACT+'</a></p>'
