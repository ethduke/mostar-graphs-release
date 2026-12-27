"""Enumerate all unmarked connected bipartite graphs of order eight."""
from itertools import combinations_with_replacement, permutations
from collections import Counter
from math import factorial
import json

def catalogue(n):
    for a in range(1,n//2+1):
        b=n-a
        def transpose(cols):
            return tuple(sum(((x>>i)&1)<<j for j,x in enumerate(cols)) for i in range(a))
        maps=[[sum(((x>>i)&1)<<j for j,i in enumerate(order)) for x in range(1<<a)] for order in permutations(range(a))]
        def images(cols):
            for m in maps: yield tuple(sorted(m[x] for x in cols))
        for cols in combinations_with_replacement(range(1,1<<a),b):
            if min(images(cols))!=cols:continue
            if a==b and min(images(transpose(cols)))<cols:continue
            edges=[(i,j+a) for i in range(a) for j,x in enumerate(cols) if x>>i&1]
            d=[[0 if i==j else 99 for j in range(n)] for i in range(n)]
            for i,j in edges:d[i][j]=d[j][i]=1
            for k in range(n):
                for i in range(n):
                    for j in range(n):d[i][j]=min(d[i][j],d[i][k]+d[k][j])
            if max(d[0])>=99:continue
            T=list(map(sum,d))
            p=sum(abs(T[i]-T[j]) for i,j in edges)
            assert p==sum(abs(sum((r[i]<r[j])-(r[i]>r[j]) for r in d)) for i,j in edges)
            yield [p,a,max(map(max,d)),list(cols),T]

if __name__=='__main__':
    for n in range(2,9):
        rows=sorted(catalogue(n))
        print(n,len(rows),sorted(Counter(r[0] for r in rows).items()))
    print(rows[:12])
    open('eight.json','w').write(json.dumps(rows))
