"""Rebuild a small unmarked census using the article's local enumerator."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import runpy

import networkx as nx

TOOLS = Path(__file__).resolve().parent
HERE = TOOLS.parent / 'src/mostar_graphs/data'
catalogue = runpy.run_path(str(TOOLS / 'eight.py'))['catalogue']
# OEIS A005142, starting at n=2
totals = [1, 1, 3, 5, 17, 44, 182, 730, 4032]


def graph(n, a, masks):
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from((i, j) for j, mask in enumerate(masks, a)
                     for i in range(a) if mask & (1 << i))
    return G


def main():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    rows, counts = [], Counter()
    for n, expected in enumerate(totals, 2):
        classes = defaultdict(list)
        histogram = Counter()
        for p, a, diam, masks, T in sorted(catalogue(n)):
            G = graph(n, a, masks)
            code = nx.to_graph6_bytes(G, header=False).decode().strip()
            H = nx.from_graph6_bytes(code.encode())
            assert nx.utils.graphs_equal(G, H)
            assert nx.is_bipartite(H) and nx.is_connected(H)
            D = dict(nx.all_pairs_shortest_path_length(H))
            assert T == [sum(D[v].values()) for v in H]
            assert diam == max(max(d.values()) for d in D.values())
            assert p == sum(abs(T[u] - T[v]) for u, v in H.edges())
            # Use unrestricted isomorphisms. The bucket key is invariant under side exchange.
            key = (p, diam, tuple(sorted((T[v], H.degree(v)) for v in H)))
            assert not any(nx.is_isomorphic(H, other) for other in classes[key])
            classes[key].append(H)
            rows.append((n, p, diam, a, G.number_of_edges(), code))
            counts[n, p, diam] += 1
            histogram[p] += 1
        assert sum(histogram.values()) == expected
        print(n, expected, {p: histogram[p] for p in range(0, 17, 2) if histogram[p]})
    for file, fields, records in [
        ('census.csv', ['n', 'mostar', 'diameter', 'smaller_part', 'edges', 'graph6'], rows),
        ('counts.csv', ['n', 'mostar', 'diameter', 'classes'],
         [(*key, count) for key, count in sorted(counts.items())]),
    ]:
        with (HERE / file).open('w', newline='') as out:
            writer = csv.writer(out, lineterminator='\n')
            writer.writerow(fields)
            writer.writerows(records)


if __name__ == '__main__':
    main()
