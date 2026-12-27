"""Recompute the tables. Add --graphs to reproduce the graph inputs with NetworkX 3.5."""
import csv
import json
import sys
from statistics import median
from holdout import BASE, CG, METHODS, SEED, graphs, ratio, summary

def check(rebuild=False):
    records=json.loads((BASE/'docs/timings.json').read_text())
    assert set(records)=={'mac','linux'}
    check_rows=[]
    for host,study in records.items():
        rows=study['rows']
        assert study['meta']['cgtea']==CG
        assert len(rows)==len({r['sha256'] for r in rows})==96
        assert {r['family'] for r in rows}=={'biclique','regular4','tree','ladder','barbell','cyclic'}
        for r in rows:
            assert r['ordinal']==4*(r['seed']-SEED)+r['layout']
            assert tuple(r['wall'])==(METHODS if r['family']=='cyclic' else METHODS[:-1])
            fields='ordinal family n edges p diameter route seed layout order_seed sha256'.split()
            for k,(method,series) in enumerate(r['wall'].items()):
                assert len(series)==len(r['cpu_ticks'][method])==8 and min(series)>0
                for i,ns in enumerate(series,1):
                    pos=5 if k==4 else 1+(k-i-r['ordinal'])%4
                    row=[host]+[r[x] for x in fields]+[method,i,pos,ns,r['cpu_ticks'][method][i-1],r['hz']]
                    check_rows.append(['' if v is None else str(v) for v in row])
        for key in ('cgtea','adaptive','queue','disabled'):
            chosen=[r for r in rows if key in r['wall'] and (key=='disabled' or r['layout'])]
            n=sum(ratio(r,key)>1 for r in chosen)
            print(host,key,n,'of',len(chosen),summary(rows,key) if key!='disabled' else '')
        print('564 vertices, median milliseconds')
        for r in rows:
            if r['n']==564:
                print(r['layout'],{k:median(v)/1e6 for k,v in r['wall'].items()})
    with (BASE/'docs/timings.csv').open() as f:
        reader=csv.reader(f)
        next(reader)
        assert list(reader)==check_rows
    pairs=list(zip(records['mac']['rows'],records['linux']['rows'],strict=True))
    for a,b in pairs:
        assert all(a[k]==b[k] for k in fields)
    if rebuild:
        import networkx as nx
        if nx.__version__!='3.5':
            raise ValueError('Reproduce the inputs with NetworkX 3.5')
        for (a,b),(expected,data) in zip(pairs,graphs(),strict=True):
            assert all(a[k]==v for k,v in expected.items()),expected
        print('Reconstructed 96 ordered inputs and checked all reference scores and diameters.')
    large=json.loads((BASE/'docs/large.json').read_text())
    print('10,000 vertices, median seconds',{k:median(v)/1e9 for k,v in large['wall'].items()})

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    check('--graphs' in sys.argv)
