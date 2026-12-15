"""Shared class-code matching rules; no edits to source labels or layers."""
from .records import label

def class_name(code, matching):
    raw=label(code)
    value=label(matching.get(raw,raw))
    if not value:
        raise ValueError('Every retained class code needs a nonempty common class name.')
    return value

def match_records(records, map_labels=None, reference_labels=None):
    output=[]
    for row in records:
        raw_map=label(row.get('map_code',row['map_class']))
        raw_ref=label(row.get('reference_code',row['ref_class']))
        output.append(dict(row,map_code=raw_map,reference_code=raw_ref,
            map_class=class_name(raw_map,map_labels or {}),ref_class=class_name(raw_ref,reference_labels or {})))
    return output

def matched_population(counts, map_labels, names):
    weights={}
    for code,count in counts.items():
        name=class_name(code,map_labels)
        weights[name]=weights.get(name,0)+count
    missing=set(weights)-set(names)
    if missing:
        raise ValueError('Positive-population classes have no matrix row: '+', '.join(sorted(missing))+'. Match the codes and import observations covering every population stratum before weighted assessment.')
    return [weights.get(name,0) for name in names]
