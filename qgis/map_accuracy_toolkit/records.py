"""Strict record/matrix conversion independent of Qt and QGIS."""
import csv
import io
import math

REQUIRED = ('map_class', 'ref_class')

def label(value):
    if value is None:
        return ''
    if isinstance(value, float):
        if not math.isfinite(value):
            return ''
        if value.is_integer():
            return str(int(value))
    return str(value).strip()

def from_records(records):
    if not records:
        raise ValueError('No usable paired records remain.')
    rows = []
    for index, record in enumerate(records, 1):
        row = {key:label(value) for key,value in record.items()}
        for key in ('map_class','ref_class','model_b','block_id'): row.setdefault(key,'')
        if any(not row[key] for key in REQUIRED):
            raise ValueError('Missing map/reference class at record {0}.'.format(index))
        rows.append(row)
    for optional in ('model_b','block_id'):
        values = [bool(row[optional]) for row in rows]
        if any(values) and not all(values):
            raise ValueError('Supply '+optional+' for every retained record, or omit it entirely.')
    names = sorted(set(row[key] for row in rows for key in ('map_class','ref_class','model_b') if row[key]))
    if not 2 <= len(names) <= 100:
        raise ValueError('Use between 2 and 100 distinct classes.')
    lookup = {name:i for i,name in enumerate(names)}
    matrix = [[0]*len(names) for _ in names]
    for row in rows:
        matrix[lookup[row['map_class']]][lookup[row['ref_class']]] += 1
    return {'names':names,'matrix':matrix,'weights':[0]*len(names),'design':'srs','area':None,'mode':'accuracy','reps':0}, rows

def load_pairs(text):
    text = text.lstrip('\ufeff')
    lines = text.splitlines()
    if not lines:
        raise ValueError('Empty CSV file.')
    reader = csv.DictReader(io.StringIO(text), delimiter='\t' if '\t' in lines[0] else ',')
    headers = [name.strip() for name in (reader.fieldnames or [])]
    if not all(key in headers for key in REQUIRED):
        raise ValueError('Required CSV headers: map_class, ref_class.')
    reader.fieldnames = headers
    records = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError('CSV row length does not match its headers.')
        if any(label(value) for value in row.values()):
            records.append(row)
    return from_records(records)

def load_matrix(text):
    lines = text.lstrip('\ufeff').splitlines()
    if not lines:
        raise ValueError('Empty matrix CSV.')
    rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO('\n'.join(lines)), delimiter='\t' if '\t' in lines[0] else ',') if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError('Empty matrix CSV.')
    names = rows[0][1:]
    if not 2 <= len(names) <= 100 or len(set(names)) != len(names) or any(not name for name in names):
        raise ValueError('Use 2–100 unique, nonempty matrix class labels.')
    if len(rows) != len(names)+1 or any(len(row) != len(names)+1 for row in rows[1:]):
        raise ValueError('Expected a labelled square matrix: header, row labels and matching counts.')
    if [row[0] for row in rows[1:]] != names:
        raise ValueError('Matrix row and column names must match in the same order.')
    matrix = [[float(value) for value in row[1:]] for row in rows[1:]]
    if any(not math.isfinite(value) or value < 0 or value != int(value) for row in matrix for value in row):
        raise ValueError('Matrix cells must be finite, nonnegative integer counts.')
    if sum(map(sum,matrix)) <= 0 or sum(map(sum,matrix)) > 1e12:
        raise ValueError('Use a nonempty matrix with at most 1e12 observations.')
    return dict(names=names,matrix=matrix,weights=[0]*len(names),design='srs',area=None,mode='accuracy',reps=0)

def metric_rows(result, names, selected=None):
    output = []
    allowed = None if selected is None else set(selected)
    for key, estimate in result['overall'].items():
        if allowed is not None and key not in allowed:
            continue
        ci = result['overall_ci'].get(key, [None,None])
        output.append([key,'Overall',estimate,ci[0],ci[1]])
    for key, values in result['class_metrics'].items():
        if allowed is not None and key not in allowed:
            continue
        intervals = result['class_ci'].get(key, [[None,None] for _ in names])
        for index, name in enumerate(names):
            output.append([key,name,values[index],intervals[index][0],intervals[index][1]])
    return output

def write_csv(path, header, rows):
    with open(path,'w',newline='',encoding='utf-8-sig') as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
