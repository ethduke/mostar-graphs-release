"""Exact unweighted Mostar scores, including a checked short-diameter path."""
from dataclasses import dataclass

import networkx as nx

from .packed import NativeUnavailable, PackedGraph, _native, pack

from ._distances import distance_profiles


@dataclass(frozen=True)
class Stats:
    """Graph order, edge count, diameter and sum of absolute edge imbalances."""

    n: int
    edges: int
    diameter: int
    mostar: int


def _short(G):
    """Return transmissions and diameter if all opposite pairs are within three."""
    try:
        color = nx.bipartite.color(G)
    except nx.NetworkXError:
        return None

    bit = {v: 1 << i for i, v in enumerate(G)}
    sides = [0, 0]
    one = {}
    for v in G:
        sides[color[v]] |= bit[v]
        one[v] = sum(bit[u] for u in G[v])
        if not one[v]:
            raise ValueError("Expected a connected graph")

    # Closed distance-two neighborhood restricted to the source side.
    two = {}
    for v in G:
        mask = 0
        for u in G[v]:
            mask |= one[u]
        two[v] = mask

    T = {}
    diameter = 1
    for v in G:
        same, opposite = sides[color[v]], sides[1 - color[v]]
        three = 0
        for u in G[v]:
            three |= two[u]
            if three == opposite:
                break
        else:
            return None
        # Every other same-side target has a neighbor within three.
        a, b = same.bit_count(), opposite.bit_count()
        misses = a - two[v].bit_count()
        T[v] = 2 * (a - 1) + 3 * b - 2 * (len(G[v]) - misses)
        if misses:
            diameter = 4
        elif len(G[v]) != b:
            diameter = max(diameter, 3)
        elif a > 1:
            diameter = max(diameter, 2)
    return T, diameter


def _cached(G):
    """Exact unweighted BFS with a call-local union table and dense bit labels."""
    bits = {v: 1 << i for i, v in enumerate(G)}
    masks = [sum(bits[u] for u in G[v]) for v in G]
    profiles = distance_profiles(masks, (1 << len(G)) - 1)
    totals = {}
    diameter = 0
    for v, (_, total, eccentricity) in zip(G, profiles):
        totals[v] = total
        diameter = max(diameter, eccentricity)
    return totals, diameter


def _choose(G, n, edges):
    # Frozen from the initial sweep. This predicts cost only, never correctness.
    if n <= 16:
        return "cached"
    if n > 10_000:
        # Preserve the old path outside the calibrated range. A dense union
        # table or even a full set of masks can be costly on huge sparse graphs.
        return "short" if edges >= n * n // 64 else "bfs"
    if n >= 256 and 10 * edges >= n * n:
        degree, remainder = divmod(2 * edges, n)
        if not remainder and all(d == degree for _, d in G.degree()):
            return "cached"
    return "short"


def _mixed_blocks(G):
    """Count mixed eight-vertex blocks in four evenly spaced adjacency rows."""
    order = list(G)
    n = len(order)
    mixed = 0
    for i in range(4):
        neighbors = G[order[i * n // 4]]
        for j in range(0, n - 7, 8):
            first = order[j] in neighbors
            for k in range(j + 1, j + 8):
                if (order[k] in neighbors) != first:
                    mixed += 1
                    break
    return mixed, 4 * (n // 8)


_MIXED_QUARTERS = 3


def _ordered(G, n, edges):
    """Experimental alternative to auto that reads but never changes node order."""
    choice = _choose(G, n, edges)
    if n >= 256 and choice == "cached" and 5 * edges < n * n:
        mixed, total = _mixed_blocks(G)
        if 4 * mixed > _MIXED_QUARTERS * total:
            return "short"
    return choice


def measure_with_method(G, *, method="auto"):
    """Return (Stats, actual method). A rejected auto formula falls back to BFS.

    Compact station certificates report "certificate". Singletons report
    "trivial". No graph attributes or precomputed scores inform selection.
    """
    from .station import StationGraph
    if isinstance(G, StationGraph):
        if method not in ("auto", "ordered"):
            raise ValueError("Compact station graphs use their exact distance certificate")
        return G.stats, "certificate"
    if method not in ("auto", "ordered", "short", "cached", "bfs", "native"):
        raise ValueError("method must be auto, ordered, short, cached, bfs or native")
    if method == "native" or isinstance(G, PackedGraph):
        snapshot = pack(G)
        if snapshot.n == 1:
            return Stats(1, 0, 0, 0), "trivial"
        if method in ("auto", "native"):
            try:
                diameter, score = _native(snapshot)
            except NativeUnavailable:
                if method == "native":
                    raise
            else:
                return Stats(snapshot.n, snapshot.number_of_edges(), diameter, score), "native"
        G = snapshot.to_networkx()
    if not G or G.is_directed() or G.is_multigraph():
        raise ValueError("Expected a nonempty simple undirected graph")
    n, edges = len(G), G.number_of_edges()
    if nx.number_of_selfloops(G):
        raise ValueError("Expected a loopless graph")
    if n == 1:
        return Stats(1, 0, 0, 0), "trivial"

    if method == "ordered":
        chosen = _ordered(G, n, edges)
    else:
        chosen = _choose(G, n, edges) if method == "auto" else method
    if chosen == "short":
        result = _short(G)
        if result is None:
            if method == "short":
                raise ValueError("Expected a connected bipartite graph of diameter at most four")
            chosen = "bfs"
        else:
            T, diameter = result
    if chosen == "cached":
        T, diameter = _cached(G)
    elif chosen == "bfs":
        T, diameter = {}, 0
        for v, dist in nx.all_pairs_shortest_path_length(G):
            if len(dist) != n:
                raise ValueError("Expected a connected graph")
            T[v] = sum(dist.values())
            diameter = max(diameter, max(dist.values()))
    score = sum(abs(T[u] - T[v]) for u, v in G.edges)
    return Stats(n, edges, diameter, score), chosen


def measure(G, *, method="auto"):
    """Score a connected simple undirected graph, ignoring edge attributes.

    Auto selects a checked short-distance formula or cached BFS through
    10,000 vertices. General BFS handles inputs outside the formula domain.
    PackedGraph inputs prefer native scoring and fall back to Python if
    unavailable. Explicit "native" requires the C++17 backend.
    Experimental "ordered" also considers the iteration order of the nodes.
    Use "short", "cached" or "bfs" to force a particular implementation.
    """
    return measure_with_method(G, method=method)[0]


def mostar_index(G, *, method="auto"):
    """Return only the unweighted Mostar index."""
    return measure(G, method=method).mostar
