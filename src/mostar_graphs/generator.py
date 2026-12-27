"""Construct verified bipartite witnesses of diameter four or eleven."""
from random import Random

import networkx as nx

from ._cyclic import candidates
from .metrics import measure


class GenerationError(RuntimeError):
    """A supported request failed finite validation or exhausted its budget."""


def generate(n, p, *, diameter=4, seed=0, attempts=32):
    """Return a NetworkX graph (diameter 4) or compact StationGraph (diameter 11).

    The diameter-eleven mode uses even p from 4 to 14, for example n=260000.
    Its finite fill has no retry loop.

    The randomized cyclic branch
    supports even n >= 256 and even 16 <= p <= n/8. Its seed controls the
    incidence fill. Neither branch is a uniform sampler. Unsupported parameters
    raise ValueError. Failed construction raises GenerationError.
    """
    if type(diameter) is not int or diameter not in (4, 11):
        raise ValueError("Choose diameter 4 or 11")
    if any(type(x) is not int for x in (n, p, seed, attempts)):
        raise TypeError("n, p, seed and attempts must be integers")
    if n < 5 or p < 0 or attempts < 1:
        raise ValueError("Expected n >= 5, p >= 0 and attempts >= 1")
    if diameter == 11:
        from .station import station_graph
        return station_graph(n, p, seed=seed)
    if n >= 256 and p >= 16 and n % 2 == 0 and p % 2 == 0 and p <= n // 8:
        graphs = candidates(n, p, Random(seed), attempts)
    else:
        raise ValueError("Cyclic mode requires even n >= 256 and even 16 <= p <= n/8")
    for G in graphs:
        try:
            stats = measure(G, method="short")
        except ValueError:
            continue
        if (stats.n, stats.mostar, stats.diameter) == (n, p, 4):
            return G
    raise GenerationError(f"No validated witness for n={n}, p={p}. "
                          "This does not prove nonexistence.")
