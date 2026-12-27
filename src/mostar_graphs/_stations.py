"""Finite realization of §3. IDs 0..core_size-1 precede the two blocks."""
from dataclasses import dataclass
from math import isqrt
from random import Random

import networkx as nx

from .generator import GenerationError

CASES = (((0, 16), (1, 114)), ((1, 3), (0, 36)), ((1, 13), (0, 16)),
         ((0, 28), (1, 117)), ((0, 16), (1, 5)), ((1, 107), (0, 22)))
U = sum(1 << (6*i) for i in range(5))
V = sum(1 << (5*i+(i+1) % 5) for i in range(5))


def require(test, message):
    if not test:
        raise GenerationError(message)


@dataclass(frozen=True)
class Group:
    """Consecutive vertices sharing terminal contacts and ordinary degree."""
    size: int
    channels: int
    flag: bool
    degree: int
    color: int  # Fano point or line label, internal to the ordinary block


@dataclass(frozen=True)
class Tile:
    """Balanced rectangle. Each edge has exactly one slot 0 <= k < count."""
    row: int
    col: int
    count: int
    r0: int
    c0: int

    def span(self, i, height):
        q, rem = divmod(self.count, height)
        t = (i-self.r0) % height
        return q*t + min(t, rem), q + (t < rem)

    def row_at(self, k, height):
        q, rem = divmod(self.count, height)
        t = k // (q+1) if k < rem*(q+1) else (k-rem) // q
        return (self.r0+t) % height


def parameters(n, p):
    if type(n) is not int or type(p) is not int:
        raise TypeError("n and p must be integers")
    if p not in range(4, 15, 2) or n % 2:
        raise ValueError("Diameter eleven requires even n and p in {4,6,8,10,12,14}")
    w = p // 2
    u, v, d = w//2, (w+1)//2, w % 2
    m = (n - 3402 - 3*w - d) // 2
    if m < 1:
        raise ValueError("Order is too small for the station core and blocks")
    r, b = CASES[w-2][m % 2]
    R = [m//2+r, m//2]
    C = [m+d-R[0], m-R[1]]
    X, Z = sum(R), sum(C)
    Y, L = 302+2*w, 301+2*w
    A = 19682+25*(u-1)+16*d
    B = 17274+33*(u-1)+20*d
    F = 17578+35*(u-1)+21*d
    alpha, beta = (A-B)//2, (A-F-X+Z)//2
    lam = (X-Z+Y+w)//2
    chi = [int(j < v)+int(j < u) for j in range(25)]
    t = 124*((m+248-4*b)//496)+b
    flags = [(t+1)//2, t//2]
    pt = [t-alpha-h for h in chi]
    qt = [t-beta]*25

    def split(totals, diffs):
        return [[(z+sign*h)//2 for z,h in zip(totals,diffs)] for sign in (1,-1)]

    cols = split(pt, [x % 2 for x in pt])
    qdiff = [x % 2 for x in qt]

    def deficit(i, qs):
        return (C[i]*(L+t+lam) - sum((62+h)*x for x,h in zip(cols[i], chi))
                - Y*flags[i] - R[i]*(L+t) + 62*sum(qs[i]))

    rows = split(qt, qdiff)
    W = deficit(1, rows)-deficit(0, rows)
    require(W % 124 == 0, "Incompatible residue")
    qdiff[0] += W//62
    rows = split(qt, qdiff)
    D = deficit(0, rows)
    require(D == deficit(1, rows) and D > 0, "Incompatible margin deficits")
    a = isqrt(D)
    b, c = divmod(D, a)
    # Counts of U,V rows with their numbers of disjoint opposite partners.
    special = (((a, U, b), (1, V, c)), ((b, V, a), (c, U, 1)))
    return R, C, rows, cols, flags, special, L+t, lam, chi, Y


def _groups(side, length, targets, exceptional, flag_count, base, weights, Y, rng):
    """Choose contiguous padding intervals on a cyclic list of eligible lines.

    This keeps the number of distinct vertex groups bounded as the order grows.
    Each original grid line is divided among seven Fano classes.
    """
    regular = length - sum(size for size, _, _ in exceptional)
    require(regular >= 35, "Insufficient ordinary vertices. Try n=260000")
    pieces = []
    for i in range(35):
        line, color = divmod(i, 7)
        grid = sum(1 << (5*j+line if side else 5*line+j) for j in range(5))
        pieces.append((regular//35 + (i < regular % 35), grid, False, color))

    def pad(parts, amount, channel):
        # A flag uses channel=0. Exceptional rows never participate.
        total = sum(size for size, mask, _, _ in parts if not mask & channel)
        require(0 <= amount <= total, "Channel capacities exceeded. Try n=260000")
        if not amount:
            return parts
        start = rng.randrange(total)
        result = []
        for size, mask, flagged, color in parts:
            if mask & channel:
                result.append((size, mask, flagged, color))
                continue
            cuts = sorted({0, size} | {x for x in (start, (start+amount) % total)
                                      if 0 < x < size})
            for lo, hi in zip(cuts, cuts[1:]):
                hit = (lo-start) % total < amount
                result.append((hi-lo, mask | (channel if hit else 0),
                               flagged or (hit and not channel), color))
            start = (start-size) % total
        return result

    # Spread flags across every grid line before padding the channels.
    if flag_count:
        for line in reversed(range(5)):
            lo = line*7
            pieces[lo:lo+7] = pad(pieces[lo:lo+7], flag_count//5 + (line < flag_count % 5), 0)
    for j, target in enumerate(targets):
        bit = 1 << j
        used = sum(s for s, mask, _, _ in pieces if mask & bit)
        used += sum(s for s, mask, _ in exceptional if mask & bit)
        pieces = pad(pieces, target-used, bit)

    groups = []
    for size, mask, flag, color in pieces:
        loss = sum(k for j,k in enumerate(weights) if mask >> j & 1)
        groups.append(Group(size, mask, flag, base-loss-Y*flag, color))
    for size, mask, misses in exceptional:
        for color in range(7):
            part = size//7 + (color < size % 7)
            if part:
                groups.append(Group(part, mask, False, base-310+misses, color))
    rng.shuffle(groups)
    return tuple(groups)


def _mandatory(row, col):
    # Translates of {0,1,3} mod 7 pairwise intersect, including after transposition.
    return (col.color-row.color) % 7 in (0, 1, 3)


def _tiles(rows, cols):
    """Route residual counts by integral flow. Split all totals equitably."""
    graph = nx.DiGraph()
    left = [a.size*a.degree for a in rows]
    right = [b.size*b.degree for b in cols]
    for i, a in enumerate(rows):
        for j, b in enumerate(cols):
            capacity = a.size*b.size
            if _mandatory(a, b):
                left[i] -= capacity
                right[j] -= capacity
            else:
                graph.add_edge(i, ~j, capacity=capacity)
    require(min(left+right) >= 0 and sum(left) == sum(right), "Bad residual margins")
    graph.add_edges_from(("s", i, {"capacity": d}) for i,d in enumerate(left))
    graph.add_edges_from((~j, "t", {"capacity": d}) for j,d in enumerate(right))
    value, flow = nx.maximum_flow(graph, "s", "t", flow_func=nx.algorithms.flow.dinitz)
    require(value == sum(left), "Residual transportation is infeasible")
    r0, c0 = [0]*len(rows), [0]*len(cols)
    for i, a in enumerate(rows):
        for j, b in enumerate(cols):
            count = a.size*b.size if _mandatory(a,b) else flow[i][~j]
            if count:
                yield Tile(i, j, count, r0[i], c0[j])
                r0[i] = (r0[i]+count) % a.size
                c0[j] = (c0[j]+count) % b.size


def blocks(n, p, seed):
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    R, C, q, h, y, special, base, lam, chi, Y = parameters(n, p)
    rng = Random(seed)
    for i in range(2):
        rows = _groups(i, R[i], q[i], special[i], 0, base, [62]*25, Y, rng)
        cols = _groups(i, C[i], h[i], (), y[i], base+lam, [62+k for k in chi], Y, rng)
        yield rows, cols, tuple(_tiles(rows, cols))
