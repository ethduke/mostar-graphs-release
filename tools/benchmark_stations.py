"""Cold-core and warm construction times, including two-sided certification."""
import hashlib
import json
import platform
import sys
from time import perf_counter

import networkx as nx

from mostar_graphs import generate
from mostar_graphs.station import _core


def trial(n, p, seed):
    before = perf_counter()
    g = generate(n, p, diameter=11, seed=seed)
    elapsed = perf_counter()-before
    record = g.to_json().encode()
    costs = list(g.positive_edges())
    if len(costs) != p//2 or any(c != 2 for a,b,c in costs):
        raise RuntimeError("Unexpected positive edges")
    return dict(n=n, p=p, seed=seed, seconds=elapsed, edges=g.number_of_edges(),
                diameter=g.stats.diameter, bytes=len(record), positive=len(costs),
                sha256=hashlib.sha256(record).hexdigest())


if __name__ == "__main__":
    rows = []
    for p in range(4, 15, 2):
        _core.cache_clear()
        for seed in range(3):
            for n in (260000, 260002):
                row = trial(n, p, seed)
                row["cold_core"] = seed == 0 and n == 260000
                print(p, n, seed, row["edges"], round(row["seconds"], 3), file=sys.stderr)
                rows.append(row)
    print(json.dumps(dict(python=platform.python_version(), system=platform.system(),
                          machine=platform.machine(), networkx=nx.__version__,
                          trials=rows), indent=2))
