"""Standalone check of the supplied fixtures. Python 3.10+, no dependencies."""
import csv
import gzip
import json
import sys
import hashlib
from collections import Counter
from itertools import groupby
from pathlib import Path

if __package__:
    from ._distances import distance_sums
else:
    from _distances import distance_sums

HERE = Path(__file__).resolve().parent / 'data'


def decode(line):
    data = [v-63 for v in line.strip()]
    assert all(0 <= v < 64 for v in data)
    n, offset = data[0], 1
    if n == 63:
        assert data[1] != 63
        n, offset = data[1]*4096 + data[2]*64 + data[3], 4
    assert len(data) == offset + (n*(n-1)//2 + 5)//6
    masks = [0] * n
    bits = (b >> k & 1 for b in data[offset:] for k in range(5, -1, -1))
    for i in range(n):
        for j in range(i):
            if next(bits):
                masks[i] |= 1 << j
                masks[j] |= 1 << i
    assert not any(bits)
    return masks


def vertices(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask ^= b


def layers(G, root):
    seen = front = 1 << root
    while front:
        yield front
        nxt = 0
        for j in vertices(front):
            nxt |= G[j]
        front = nxt & ~seen
        seen |= front
    assert seen.bit_count() == len(G)


def check(G):
    L = [list(layers(G, i)) for i in range(len(G))]
    color = sum(L[0][::2])
    assert all((G[i] & color) in (0, G[i]) and bool(G[i] & color) != bool((color >> i) & 1)
               for i in range(len(G)))
    T = [sum(d * m.bit_count() for d, m in enumerate(row)) for row in L]
    positive, edges = [], set()
    for i, mask in enumerate(G):
        for j in vertices(mask):
            if i >= j:
                continue
            edges.add((i, j))
            # Bipartite edge endpoints have distances differing by exactly one.
            closer = sum((a & b).bit_count() for a, b in zip(L[i], L[j][1:]))
            assert 2*closer-len(G) == T[j]-T[i]
            if T[i] != T[j]:
                positive.append([i, j, abs(T[i]-T[j])])
    a = min(color.bit_count(), len(G) - color.bit_count())
    return dict(n=len(G), mostar=sum(e[-1] for e in positive), diameter=max(map(len, L))-1,
                edges=len(edges), transmission_counts={str(k): v for k, v in Counter(T).items()},
                positive_edges=positive), edges, a


def small():
    X, Y = map(decode, (HERE / 'tiny.g6').read_bytes().splitlines())
    assert list(map(int.bit_count, X)) == list(map(int.bit_count, Y))
    for graph, expected in [(X, 4), (Y, 8)]:
        info, _, _ = check(graph)
        assert (info['mostar'], info['diameter'], info['edges']) == (expected, 3, 11)
        assert [sum(d * m.bit_count() for d, m in enumerate(layers(graph, i)))
                for i in range(8)] == [12, 14, 12, 12, 14, 12, 12, 12]
    print('Tiny pair verified: 4 and 8, same degrees and vertex transmissions')
    counts = Counter()
    with (HERE / 'census.csv').open() as f:
        for row in csv.DictReader(f):
            info, _, a = check(decode(row['graph6'].encode()))
            assert a == int(row['smaller_part'])
            for key in ('n', 'mostar', 'diameter', 'edges'):
                assert info[key] == int(row[key])
            counts[info['n'], info['mostar'], info['diameter']] += 1
    with (HERE / 'counts.csv').open() as f:
        reader = csv.reader(f)
        next(reader)
        assert list(reader) == [list(map(str, (*k, v))) for k, v in sorted(counts.items())]
    assert sum(counts.values()) == 5015
    print('Census verified:', sum(counts.values()), 'graphs in', len(counts), 'bins')
    cases = json.loads((HERE / 'pair.json').read_text())
    G, H = map(decode, (HERE / 'pair.g6').read_bytes().splitlines())
    assert list(map(int.bit_count, G)) == list(map(int.bit_count, H))
    first, E, a = check(G)
    second, F, b = check(H)
    assert first == cases['cyclic'] and second == cases['switched']
    assert a == b == 200 and first['mostar'] == 16 and second['mostar'] == 2910
    assert E-F == set(map(tuple, cases['removed'])) and F-E == set(map(tuple, cases['added']))
    print('Pair verified: 16 and 2910, same degrees and diameter')


def cores():
    with gzip.open(HERE / 'targets.csv.gz', 'rt') as f, gzip.open(HERE / 'augmented.g6.gz') as graphs:
        grouped = groupby(csv.DictReader(f), key=lambda r: int(r['w']))
        for w, line, (group, items) in zip(range(2, 8), graphs, grouped, strict=True):
            G, rows = decode(line), list(items)
            assert w == group and len(G) == len(rows) == 3404 + 3*w
            assert [int(r['id']) for r in rows] == list(range(len(G)))
            real = sum(1 << i for i, r in enumerate(rows) if int(r['weight']))
            assert real == (1 << (len(G)-2)) - 1
            assert all((r['family'] == 'd') == (r['expected_sum'] == '') == (i >= len(G)-2)
                       for i, r in enumerate(rows))
            for i, s in distance_sums(G, real):
                assert s == int(rows[i]['expected_sum']), (w, i, s)
            print('Augmented case', w, 'verified', real.bit_count(), 'distance sums', flush=True)


def verify(include_cores=False):
    """Check packaged hashes and graph-level invariants without NetworkX scoring."""
    if not __debug__:
        raise RuntimeError("Run verification with assertions enabled")
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split()
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {name}")
    small()
    if include_cores:
        cores()


if __name__ == "__main__":
    verify("--cores" in sys.argv)
