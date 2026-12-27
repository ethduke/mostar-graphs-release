"""Export the six augmented distance-test graphs, never the completed witnesses."""
from pathlib import Path
import gzip
import runpy

TOOLS = Path(__file__).resolve().parent
HERE = TOOLS.parent / 'src/mostar_graphs/data'
graph = runpy.run_path(str(TOOLS / 'cores.py'))['graph']


def write(name, raw):
    with (HERE / name).open('wb') as f:
        with gzip.GzipFile(filename='', fileobj=f, mode='wb', mtime=0) as gz:
            gz.write(raw)


def encode(G, vertices):
    # graph6 scans the upper triangle by columns. This range uses the 18-bit order.
    n = len(vertices)
    assert 63 <= n <= 258047
    header = bytes([126] + [63 + ((n >> k) & 63) for k in (12, 6, 0)])
    bits = ''.join('1' if u in G[v] else '0' for i, v in enumerate(vertices) for u in vertices[:i])
    bits += '0' * (-len(bits) % 6)
    return header + bytes(63 + int(bits[i:i+6], 2) for i in range(0, len(bits), 6))


def case(w):
    u, v = w // 2, (w+1) // 2
    G = graph(u, v)
    vertices = sorted(G)
    assert len(vertices) == 3402 + 3*w + 2
    assert vertices[-2:] == [('d', 0, 0), ('d', 7, 0)]
    # Table from the finite distance lemma, in Y,P,Q order.
    A, B, F = [(19682, 17274, 17578), (19698, 17294, 17599), (19707, 17307, 17613),
               (19723, 17327, 17634), (19732, 17340, 17648), (19748, 17360, 17669)][w-2]
    rows = []
    for idx, (family, i, a) in enumerate(vertices):
        chi = int(a % 25 < u) + int(a % 25 < v)
        base = {'Y': A - 2 * (0 < i < 7), 'P': B - 2 * chi, 'Q': F}
        target = base[family] - (v-u) * i if family != 'd' else ''
        rows.append(f'{w},{idx},{family},{i},{a},{int(family != "d")},{target}\n')
    print(w, len(G), sum(map(len, G.values())) // 2, flush=True)
    return encode(G, vertices), ''.join(rows)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    lines, rows = zip(*(case(w) for w in range(2, 8)))
    write('augmented.g6.gz', b'\n'.join(lines) + b'\n')
    header = 'w,id,family,station,copy,weight,expected_sum\n'
    write('targets.csv.gz', (header + ''.join(rows)).encode())
