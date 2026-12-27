"""Finite cyclic realizations following §4 of the sublinear preprint."""
from math import isqrt

import networkx as nx


class Retry(Exception):
    """The current finite fill did not meet all the constraints."""


def _exceptional(c, ell):
    # Vertices in a row block are denoted by (block, offset).
    P = [(i, 0) for i in range(4)]
    Q = [(i, 1) for i in range(4)]
    if ell == 2:
        return [P + [(1, j) for j in range(1, c-2)]] * 2
    return [
        [P[0], P[2], Q[1], Q[3]] + [(1, j) for j in range(2, c-1)],
        P + [(1, j) for j in range(c-1, 2*c-3)],
        Q + [(0, j) for j in range(2, c-1)],
    ]


def _layout(n, p):
    N = n // 2
    c, ell = (p - 4) // 4, 2 + (p % 4) // 2
    special = _exceptional(c, ell)
    incident = {}
    for j, group in enumerate(special):
        for a in group:
            incident.setdefault(a, []).append(n-ell+j)
    opposite = {a: {v for group in special if a in group for v in group
                     if (v[0]-a[0]) % 4 == 2} for a in incident}
    rhs = sum(map(len, opposite.values())) // 2 + ell - 1
    b, r = divmod(N, 4)
    s = r % 2
    candidates = []
    for t in range(-isqrt(ell*b)-4, isqrt(ell*b)+5):
        z, rem = divmod(ell*b+s-1+(r-s)*t-t*t-rhs, 2)
        if rem:
            continue
        x = [b+z+1, b+t, b+s-z-1, b+r-s-t]
        y = [b+z, b, b+s-z, b+r-s-ell]
        if min(x+y) < 4 or any(j >= x[i]-1 for i, j in incident):
            continue
        # Split B_i between P_i and P_(i-1), respecting all four frozen totals.
        cuts = [0]
        for i in range(3):
            cuts.append(cuts[-1] + y[i+1] - x[i-2] + (i < ell))
        shift = round(sum(y[i]/2 - cuts[i] for i in range(4))/4)
        cuts = [k + shift for k in cuts]
        margin = min(min(k, m-k) for k, m in zip(cuts, y))
        if margin >= 2:
            candidates.append((max(abs(k-b) for k in x+y) - margin, x, y, cuts))
    if not candidates:
        raise ValueError("No compatible cyclic block sizes for these parameters")
    _, x, y, cuts = min(candidates)
    return c, ell, x, y, cuts, incident, opposite


def _groups(start, sizes):
    result = []
    for size in sizes:
        result.append(list(range(start, start+size)))
        start += size
    return result


def _split(total, count):
    base, extra = divmod(total, count)
    return [base + (j < extra) for j in range(count)]


def _fill(G, rows, cols, degrees, targets, rng):
    """Sample row supports, then repair column totals by single-row moves."""
    if (sum(degrees) != sum(targets) or min(degrees) < 0 or max(degrees) > len(cols)
            or min(targets) < 0 or max(targets) > len(rows)):
        raise Retry
    uses = [set() for _ in cols]
    for row, degree in zip(rows, degrees):
        for j in rng.sample(range(len(cols)), degree):
            uses[j].add(row)
    extra, missing = [], []
    for j, (users, target) in enumerate(zip(uses, targets)):
        delta = len(users)-target
        (extra if delta > 0 else missing).extend([j] * abs(delta))
    rng.shuffle(missing)
    for i, j in zip(extra, missing):
        choices = uses[i] - uses[j]
        if not choices:
            raise Retry
        row = rng.choice(sorted(choices))
        uses[i].remove(row)
        uses[j].add(row)
    for col, users in zip(cols, uses):
        G.add_edges_from((v, col) for v in sorted(users))


def _candidate(n, layout, rng):
    c, ell, x, y, cuts, incident, opposite = layout
    A, B = _groups(0, x), _groups(n//2, y)
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for (i, k), exceptional in incident.items():
        j = (i+1) % 4
        need = x[i-2] + c - len(opposite[i, k]) - len(exceptional)
        chosen = set()
        if k == 0 or (ell == 3 and k == 1):
            chosen.update(B[i][:cuts[i]])
            chosen.update(B[j][cuts[j]:])
            if k == 1 and i % 2 == 0:
                chosen.update((B[i][-1], B[j][0]))
        pool = [v for v in B[i]+B[j] if v not in chosen]
        if not len(chosen) <= need <= len(chosen)+len(pool):
            raise Retry
        chosen.update(rng.sample(pool, need-len(chosen)))
        G.add_edges_from((A[i][k], v) for v in sorted(chosen) + exceptional)

    free = [[a for k, a in enumerate(group) if (i, k) not in incident]
            for i, group in enumerate(A)]
    totals = [len(free[i]) * (x[i-2]+c) for i in range(4)]
    need = [[y[i-2]+c-len(G[v]) for v in B[i]] for i in range(4)]
    # One free integer determines all eight rectangle totals. Center the
    # densities by minimizing the sum of squared deviations from half full.
    offsets = [0]
    for i in range(1, 4):
        offsets.append(sum(need[i]) - totals[i-1] + offsets[-1])
    numerator = denominator = 0.0
    for i in range(4):
        for sign, start, width in ((1, offsets[i], y[i]),
                                   (-1, totals[i]-offsets[i], y[(i+1) % 4])):
            area = width * len(free[i])
            numerator += sign * (area/2-start) / area**2
            denominator += 1 / area**2
    first = round(numerator / denominator)
    R = [_split(first+offsets[i], len(free[i])) for i in range(4)]
    C = [_split(first+offsets[i], y[i]) for i in range(4)]
    for i in range(4):
        j = (i+1) % 4
        _fill(G, free[i], B[i], R[i], C[i], rng)
        _fill(G, free[i], B[j], [x[i-2]+c-k for k in R[i]],
              [value-k for value, k in zip(need[j], C[j])], rng)
    return G


def candidates(n, p, rng, attempts):
    layout = _layout(n, p)
    for _ in range(attempts):
        try:
            yield _candidate(n, layout, rng)
        except Retry:
            continue
