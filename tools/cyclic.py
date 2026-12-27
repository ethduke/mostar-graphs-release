"""One finite instance of §4, plus a degree-preserving perturbation. Python 3.10+."""
import json
from collections import Counter
from pathlib import Path
from random import Random

import networkx as nx

TOOLS = Path(__file__).resolve().parent
HERE = TOOLS.parent / 'src/mostar_graphs/data'


def groups(start, sizes):
    result = []
    for size in sizes:
        result.append(list(range(start, start + size)))
        start += size
    return result


def split(total, size):
    return [total // size + (j < total % size) for j in range(size)]


def rectangle(G, rows, cols, r, c, rng):
    """Bipartite Havel-Hakimi with random tie breaking and nearly equal margins."""
    assert sum(r) == sum(c)
    remaining = dict(zip(cols, c))
    for a, degree in sorted(zip(rows, r), key=lambda item: -item[1]):
        order = sorted(cols, key=lambda j: (-remaining[j], rng.random()))
        for j in order[:degree]:
            assert remaining[j] > 0
            G.add_edge(a, j)
            remaining[j] -= 1
    assert not any(remaining.values())
    # Break correlations between rows introduced by the greedy fill.
    edges = [(a, b) for a in rows for b in cols if G.has_edge(a, b)]
    for _ in range(8 * len(edges)):
        i, j = rng.sample(range(len(edges)), 2)
        a, b = edges[i]
        u, v = edges[j]
        if not G.has_edge(a, v) and not G.has_edge(u, b):
            G.remove_edges_from([edges[i], edges[j]])
            edges[i], edges[j] = (a, v), (u, b)
            G.add_edges_from([edges[i], edges[j]])


def cyclic(seed):
    # p=16, c=3, ell=2, N=200, b=50, r=s=0, t=10, z=-2.
    x, y = [49, 60, 51, 40], [48, 50, 52, 48]
    A, B = groups(0, x), groups(200, y)
    rng = Random(seed)
    G = nx.Graph()
    G.add_nodes_from(range(400))
    # From B_i, the first cut[i] columns go to P_i and the rest to P_(i-1).
    cut = [18, 18, 31, 30]
    for i in range(4):
        j = (i + 1) % 4
        frozen = B[i][:cut[i]] + B[j][cut[j]:]
        assert len(frozen) == x[i-2] - (i < 2)
        if i < 2:
            frozen.append(B[i][-1])
        G.add_edges_from((A[i][0], b) for b in frozen + [398, 399])

    # Choose the diagonal totals, then the complementary margins around the cycle.
    row_total = [(x[i] - 1) * (x[i-2] + 3) for i in range(4)]
    need = [[y[i-2] + 3 - G.degree(b) for b in B[i]] for i in range(4)]
    diag = [1347]
    for i in range(1, 4):
        diag.append(sum(need[i]) - (row_total[i-1] - diag[-1]))
    R = [split(diag[i], x[i]-1) for i in range(4)]
    C = [split(diag[i], y[i]) for i in range(4)]
    for i in range(4):
        j = (i + 1) % 4
        rectangle(G, A[i][1:], B[i], R[i], C[i], rng)
        rectangle(G, A[i][1:], B[j], [x[i-2]+3-k for k in R[i]],
                  [n-k for n, k in zip(need[j], C[j])], rng)
    return G


def measure(G):
    """Check every edge by direct votes and independently by transmission differences."""
    assert set(G) == set(range(400)) and nx.is_connected(G)
    assert all((a < 200) != (b < 200) for a, b in G.edges())
    D = dict(nx.all_pairs_shortest_path_length(G))
    T = [sum(D[v].values()) for v in range(len(G))]
    positive = []
    for u, v in sorted(tuple(sorted(e)) for e in G.edges()):
        votes = sum(1 if D[u][w] < D[v][w] else -1 if D[u][w] > D[v][w] else 0
                    for w in G)
        assert votes == T[v] - T[u]
        if votes:
            positive.append([u, v, abs(votes)])
    return dict(n=len(G), edges=G.number_of_edges(), diameter=max(max(r.values()) for r in D.values()),
                mostar=sum(e[2] for e in positive), transmission_counts=dict(sorted(Counter(T).items())),
                positive_edges=positive)


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    G = cyclic(0)
    # Exchange the endpoints of two edges within the same row class.
    b = min(set(G[1]) - set(G[0]))
    H = G.copy()
    H.remove_edges_from([(0, 398), (1, b)])
    H.add_edges_from([(1, 398), (0, b)])
    assert dict(G.degree) == dict(H.degree)
    data = dict(seed=0, removed=[[0, 398], [1, b]], added=[[1, 398], [0, b]])
    encoded = []
    for name, graph in [('cyclic', G), ('switched', H)]:
        line = nx.to_graph6_bytes(graph, header=False)
        decoded = nx.from_graph6_bytes(line.strip())
        assert nx.utils.graphs_equal(graph, decoded)
        stats = measure(decoded)
        print(name, {**stats, 'positive_edges': len(stats['positive_edges'])})
        assert stats['diameter'] == 4
        data[name] = stats
        encoded.append(line)
    assert data['cyclic']['mostar'] == 16 and len(data['cyclic']['positive_edges']) == 8
    assert data['switched']['mostar'] == 2910
    (HERE / 'pair.g6').write_bytes(b''.join(encoded))
    (HERE / 'pair.json').write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    main()
