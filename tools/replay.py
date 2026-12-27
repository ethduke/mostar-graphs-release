"""Audit fresh CGTea runs against the earlier input manifest. Rebuild the CSV and charts."""
import argparse
import csv
import io
import json
from math import exp, log
from statistics import mean, median
from holdout import BASE, CG, FAMILIES, METHODS, panel, ratio, summary

DOCS = BASE / 'docs'
RUN = DOCS / 'rerun'
KEYS = 'ordinal family n edges p diameter route seed layout order_seed sha256'.split()
LABELS = {'biclique':'Complete bipartite', 'regular4':'Random 4-regular',
          'tree':'Tree', 'ladder':'Ladder', 'barbell':'Barbell', 'cyclic':'Cyclic, index 16'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(path, original):
    metadata, *rows = map(json.loads, path.read_text().splitlines())
    target = {'mac': ('Darwin','arm64'), 'linux': ('Linux','x86_64')}[path.stem]
    require((metadata['system'],metadata['arch']) == target, 'Unexpected replay platform')
    require((metadata['cgtea'], metadata['networkx'], metadata['boost']) == (CG, '3.5', '1_85'),
            'Dependency mismatch')
    require(len(rows) == len({r['sha256'] for r in rows}) == 96, 'Expected 96 unique layouts')
    for row, ref in zip(rows, original, strict=True):
        for k in KEYS:
            expected = 'shared_neighbors' if k == 'route' and ref[k] == 'formula' else ref[k]
            require(row[k] == expected, f"{path.name}: mismatch in {k} at {ref['ordinal']}")
        methods = METHODS if row['family']=='cyclic' else METHODS[:-1]
        require(row['hz']>0, 'Invalid clock frequency')
        for field, floor in [('wall',1), ('cpu_ticks',0)]:
            require(tuple(row[field])==methods, 'Methods differ')
            for values in row[field].values():
                require(len(values)==8 and all(type(v) is int and v>=floor for v in values),
                        'Invalid timing series')
    return rows


def table():
    original = json.loads((DOCS/'timings.json').read_text())
    hosts = {p.stem: validate(p, original[p.stem]['rows']) for p in sorted(RUN.glob('*.jsonl'))}
    require(set(hosts)=={'mac','linux'}, 'Both Mac and Linux replays are required')
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator='\n')
    out.writerow(['host', *KEYS, 'method','round','position','elapsed_ns','cpu_ticks','ticks_per_second'])
    for host, rows in hosts.items():
        for r in rows:
            for k,(method,values) in enumerate(r['wall'].items()):
                for i,t in enumerate(values,1):
                    pos = 5 if k==4 else 1+(k-i-r['ordinal'])%4
                    name = 'bfs_control' if method=='disabled' else method
                    out.writerow([host, *[r[x] for x in KEYS], name, i, pos, t, r['cpu_ticks'][method][i-1], r['hz']])
    return hosts, buf.getvalue()


def large():
    record = json.loads((RUN/'large.json').read_text())
    old = json.loads((DOCS/'large.json').read_text())
    for k in ('n','edges','p','diameter','seed','sha256','position'):
        require(record[k]==old[k], 'Large graph mismatch')
    for field in ('wall','cpu'):
        for key in ('formula','direct'):
            series = record[field][key]
            require(len(series)==3 and min(series)>0, 'Invalid large replay')
    return {key:median(vals)/1e9 for key,vals in record['wall'].items()}


def family_groups(rows):
    results = panel(rows)
    return {f:exp(mean(log(r) for (family,n),r in results.items() if family==f)) for f in FAMILIES}


def report(rows):
    metrics = summary(rows)
    for k in ('cgtea','adaptive','queue','disabled'):
        subset = [r for r in rows if k in r['wall'] and (k=='disabled' or r['layout'])]
        metrics[k+'_wins'] = sum(ratio(r,k)>1 for r in subset)
    metrics['all_cgtea_wins'] = sum(ratio(r)>1 for r in rows)
    metrics['by_family'] = family_groups(rows)
    return metrics


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='regenerate derived CSV and SVG files')
    args = parser.parse_args()
    hosts, text = table()
    path = RUN/'calls.csv'
    if args.write:
        path.write_text(text)
    require(text==path.read_text(), 'Stale replay CSV')
    print(json.dumps({host:report(rows) for host,rows in hosts.items()},indent=2))
    print('Separate large graph, median seconds',large())
    from figure import figures
    for path, content in figures(hosts).items():
        if args.write:
            path.write_text(content)
        require(path.read_text()==content,'Stale chart '+path.name)
