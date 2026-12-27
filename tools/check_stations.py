"""Check explicit-source distances without the two bounding quotient searches."""
from collections import Counter, defaultdict
import json
from time import perf_counter

from mostar_graphs import generate
from mostar_graphs.verify import vertices


def bfs(g, source):
    """BFS on individual IDs. Visit complete neighborhoods once per group.

    Complete rectangles are bulk discovered first within a BFS layer. Only
    expand individual neighbor lists if some mixed tile can still add IDs.
    """
    dist = [-1]*len(g)
    dist[source] = 0
    unseen = list(g._sizes)
    root = g._locate(source)
    unseen[root] -= 1
    front = {root: [source]}
    depth = 0
    covered = 0
    while front:
        depth += 1
        nxt = defaultdict(list)
        direct = 0
        for i in front:
            direct |= g._adj[i]
        for j in vertices(direct & ~covered):
            if unseen[j]:
                for v in range(g._starts[j], g._starts[j+1]):
                    if dist[v] < 0:
                        dist[v] = depth
                        nxt[j].append(v)
                unseen[j] = 0
        covered |= direct
        for i, nodes in front.items():
            mixed = [a+b-i for a,b in g._touching.get(i, ())]
            for u in nodes:
                if not any(unseen[j] for j in mixed):
                    break
                for v in g.neighbors(u):
                    if dist[v] == -1:
                        j = g._locate(v)
                        dist[v] = depth
                        unseen[j] -= 1
                        nxt[j].append(v)
        front = nxt
    if min(dist) < 0:
        raise RuntimeError("Unreachable vertex")
    return dist


def sources(g):
    # Pick actual copies from both ends of a disjoint pair of row groups.
    left, right = g._parts
    i, j = next((i, j) for i, a in enumerate(left[0]) for j,b in enumerate(right[0])
                if not a.channels & b.channels)
    a = len(g._sizes) - sum(len(x) for block in g._parts for x in block[:2])
    b = a + len(left[0]) + len(left[1])
    yield g._starts[a+i]
    yield g._starts[b+j]
    yield g._starts[a+len(left[0])]
    yield g._starts[b+len(right[0])]
    yield 0
    yield next(g.positive_edges())[1]


def check(g):
    roots = list(sources(g))
    results = []
    for u in roots:
        start = perf_counter()
        d = bfs(g, u)
        elapsed = perf_counter()-start
        if sum(d) != g.transmission(u) or max(d) > 11:
            raise RuntimeError("Transmission or eccentricity mismatch")
        if u == roots[0] and d[roots[1]] != 11:
            raise RuntimeError("Missing diametral pair")
        neighbors = list(g.neighbors(u))
        if not len(neighbors) == g.degree(u) == len(set(neighbors)) == d.count(1):
            raise RuntimeError("Bad neighborhood")
        if any(not g.has_edge(v,u) or d[v] != 1 for v in neighbors):
            raise RuntimeError("Inconsistent adjacency")
        results.append(dict(source=u, seconds=elapsed, transmission=sum(d),
                            shells=dict(sorted(Counter(d).items()))))
    return results


if __name__ == "__main__":
    out = {}
    for p in range(4, 15, 2):
        graph = generate(260000, p, diameter=11)
        out[p] = check(graph)
    print(json.dumps(out, indent=2))
