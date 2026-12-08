"""Portable CSV/JSON/HTML reports, with escaped user class labels."""
import html
import json
from datetime import datetime
from .records import metric_rows
from .branding import report_brand_header

def html_report(data, result, provenance, selected=None):
    escape = lambda value: html.escape('—' if value is None else str(value))
    rows = metric_rows(result,data['names'],selected)
    table = '<table><thead><tr><th>Metric</th><th>Class</th><th>Estimate</th><th>CI lower</th><th>CI upper</th></tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+escape(value)+'</td>' for value in row)+'</tr>' for row in rows)+'</tbody></table>'
    matrix = '<table><tr><th>Map / reference (or T1 / T2)</th>'+''.join('<th>'+escape(name)+'</th>' for name in data['names'])+'</tr>'+''.join('<tr><th>'+escape(name)+'</th>'+''.join('<td>'+escape(value)+'</td>' for value in data['matrix'][i])+'</tr>' for i,name in enumerate(data['names']))+'</table>'
    return '<!doctype html><meta charset="utf-8"><title>Map Accuracy Toolkit report</title><style>body{font:14px/1.6 sans-serif;margin:35px;color:#35271f}h1,h2{color:#007b78}a{color:#007b78}table{border-collapse:collapse;margin:20px 0}td,th{border:1px solid #dccbb9;padding:8px}th{background:#e2efe7}pre{white-space:pre-wrap}</style>'+report_brand_header()+'<h1>Analysis report</h1><p>Generated '+escape(datetime.now().astimezone().isoformat())+'</p><h2>Analysis settings, data sources and processing history</h2><pre>'+escape(json.dumps({'settings':{key:value for key,value in data.items() if key!='matrix'},'data_sources_and_processing_history':provenance},indent=2,ensure_ascii=False))+'</pre><h2>Input counts</h2>'+matrix+'<h2>Selected estimates</h2><p>Proportions are exported on a 0–1 scale; adjusted areas retain supplied area units. Missing values are undefined or unavailable, not zero.</p>'+table+'<h2>Assumptions</h2><ul>'+''.join('<li>'+escape(warning)+'</li>' for warning in result['warnings'])+'</ul><p>Rows are mapped/T1 classes and columns reference/T2 classes. Temporal mode describes transitions, not independent validation. See the offline plugin guide for formulas and methodological references.</p>'
