"""Frozen holdout for exact scoring. Requires a local pinned CGTea checkout."""
import argparse
from collections import defaultdict
import hashlib
import json
from math import exp, log
from pathlib import Path
import platform
from random import Random
from statistics import median, mean, quantiles
import struct
import subprocess
import tempfile

BASE = Path(__file__).resolve().parents[1]
CG = "c8e341d809a581fb2c34ff17d814af09c564fe61"
SEED = 730241
FAMILIES = ("biclique","regular4","tree","ladder","barbell","cyclic")
METHODS = ("current","adaptive","queue","cgtea","disabled")
ROUTES = ("invalid","tree","shared_neighbors","bfs","interval","biclique","clique")


def sizes(f):
    return (284,348,452,564) if f=="cyclic" else (68,148,284,452)


def graphs():
    import networkx as nx
    from mostar_graphs import generate
    # Keep the original ordinal for each seed, including after selection.
    factories = ((1, lambda n,s: nx.complete_bipartite_graph(n//2,n//2)),
                 (3, lambda n,s: nx.random_regular_graph(4,n,seed=s)),
                 (4, lambda n,s: nx.random_labeled_tree(n,seed=s)),
                 (5, lambda n,s: nx.ladder_graph(n//2)),
                 (6, lambda n,s: nx.barbell_graph(n//4,n//2)),
                 (7, lambda n,s: generate(n,16,seed=s)))
    for family,(i,fn) in zip(FAMILIES,factories,strict=True):
        for j,n in enumerate(sizes(family)):
            ordinal=i*4+j
            seed=SEED+ordinal
            g=fn(n,seed)
            distances=dict(nx.all_pairs_shortest_path_length(g))
            if any(len(d)!=n for d in distances.values()):
                raise ValueError("Disconnected graph")
            diameter=max(max(d.values()) for d in distances.values())
            # Direct definition, independent of the transmission shortcuts.
            score=sum(abs(sum((distances[u][w]<distances[v][w])-
                              (distances[v][w]<distances[u][w]) for w in g)) for u,v in g.edges)
            target={"biclique":0,"cyclic":16}.get(family)
            if target is not None and target!=score:
                raise ValueError("Generator target mismatch")
            for layout in range(4):
                permutation=list(range(n))
                order_seed=SEED*1000+4*ordinal+layout if layout else None
                if order_seed:
                    Random(order_seed).shuffle(permutation)
                rename=dict(zip(g,permutation))
                edges=sorted(tuple(sorted((rename[u],rename[v]))) for u,v in g.edges)
                data=b"".join(struct.pack("<HH",u,v) for u,v in edges)
                yield dict(family=family,n=n,seed=seed,layout=layout,order_seed=order_seed,
                           edges=len(edges),p=score,diameter=diameter,
                           sha256=hashlib.sha256(data).hexdigest()),data


def command(*args):
    return subprocess.check_output(args,text=True,cwd=BASE).strip()


def build(folder,cg,boost):
    if command('git','-C',cg,'rev-parse','HEAD')!=CG or command('git','-C',cg,'status','--porcelain'):
        raise ValueError("Use an unmodified pinned CGTea tree")
    flags=['c++','-std=c++17','-O3','-DNDEBUG']
    sources=[]
    for rev,digest in [("src/mostar_graphs/_score.cpp","a4d7644d9e063085a906a76fed294740d2748db4f478b68192d9ad3911f634df"),
                       ("tools/prior.cpp","75ea83521fb1c54725860fe6a0220161f6d4979202fd1a09b7050044371b5ead")]:
        raw=(BASE/rev).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError("Frozen source mismatch")
        sources.append(raw.decode())
    gate="bipartite && ecc <= 4 ? formula"
    if sources[0].count(gate)!=1:
        raise ValueError("Unexpected formula gate")
    sources.append("static volatile bool enable_formula=false;\n"+
                   sources[0].replace(gate,"enable_formula && "+gate))
    objects=[]
    for name,code in zip(("mostar","prior","disabled"),sources):
        src=folder/(name+".cpp")
        src.write_text(code)
        obj=src.with_suffix(".o")
        subprocess.run(flags+['-Dmostar_score='+name+'_score','-Dmostar_score_route='+name+'_score_route',
                              '-c',src,'-o',obj],check=True)
        objects.append(obj)
    exe=folder/'compare'
    subprocess.run(flags+['-I',cg,'-I',boost,BASE/'tools/holdout.cpp',BASE/'tools/queue_control.cpp',
                          *objects,'-o',exe],check=True)
    return exe


def ratio(row,key="cgtea"):
    return median(row['wall'][key])/median(row['wall']['current'])


def panel(rows,key="cgtea",shuffle=True):
    groups=defaultdict(list)
    for row in rows:
        if bool(row["layout"])==shuffle:
            groups[row["family"],row["n"]].append(ratio(row,key))
    return {k:median(v) for k,v in groups.items()}


def summary(rows,key="cgtea",shuffle=True):
    vals=panel(rows,key,shuffle)
    strata=[[log(vals[f,n]) for n in sizes(f)] for f in FAMILIES]
    rng=Random(412601)
    samples=[exp(mean(x for group in strata for x in rng.choices(group,k=4))) for _ in range(10000)]
    q=quantiles(samples,n=40,method="inclusive")
    return dict(geomean=exp(mean(map(log,vals.values()))),low=q[0],high=q[-1],
                minimum=min(vals.values()),maximum=max(vals.values()),wins=sum(x>1 for x in vals.values()))


def run(exe,stream,boost):
    import networkx as nx
    if nx.__version__!="3.5":
        raise ValueError("Use NetworkX 3.5")
    cpu=platform.machine()
    if Path('/proc/cpuinfo').exists():
        cpu=next((l.split(':')[-1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines()
                  if l.startswith('model name')),cpu)
    meta=dict(cpu=cpu,system=platform.system(),arch=platform.machine(),compiler=command("c++","--version").splitlines()[0],
              python=platform.python_version(),networkx=nx.__version__,cgtea=CG)
    meta["boost"]=next(l.split()[-1].strip('"') for l in (boost/'boost/version.hpp').read_text().splitlines()
                       if l.startswith('#define BOOST_LIB_VERSION '))
    print(json.dumps(meta),file=stream,flush=True)
    rows=[]
    with subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        for row,data in graphs():
            i=4*(row["seed"]-SEED)+row["layout"]
            keys=METHODS if row["family"]=="cyclic" else METHODS[:-1]
            header=[row[k] for k in ("n","edges","diameter","p")]+[i,len(keys)-4]
            child.stdin.write((" ".join(map(str,header))+"\n").encode()+data)
            child.stdin.flush()
            result=list(map(int,child.stdout.readline().split()))
            if len(result)!=2+8*len(keys)*3:
                raise RuntimeError((row,child.poll()))
            route,hz,*times=result
            wall,ticks=({k:[] for k in keys} for _ in range(2))
            for k,ns,cpu in zip(*[iter(times)]*3):
                wall[keys[k]].append(ns)
                ticks[keys[k]].append(cpu)
            if any(len(a)!=8 or min(a)<=0 for a in wall.values()):
                raise ValueError("Invalid timing series")
            row.update(route=ROUTES[route],wall=wall,cpu_ticks=ticks,hz=hz,ordinal=i)
            print(json.dumps(row),file=stream,flush=True)
            rows.append(row)
        child.stdin.close()
        if child.wait() or len({r["sha256"] for r in rows})!=96:
            raise ValueError("Incomplete or duplicated layouts")
    return rows


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cg',type=Path)
    parser.add_argument('boost',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        exe=build(Path(folder),args.cg.resolve(),args.boost.resolve())
        with args.out.open('x') as stream:
            rows=run(exe,stream,args.boost)
    def wins(k):
        return sum(ratio(r,k)>1 for r in rows if k in r['wall'])
    print("Results",json.dumps(dict(cg_ratio=summary(rows)['geomean'],graphs=len(panel(rows)),
          layouts=len(rows),cg_wins=wins("cgtea"),adaptive_wins=wins("adaptive"),
          queue_wins=wins("queue"),shared_neighbor_wins=wins("disabled"))))
