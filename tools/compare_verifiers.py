"""Compare identical station certificates changing only the BFS frontier union."""
import json
import platform
from statistics import median
from time import perf_counter
from unittest.mock import patch

from mostar_graphs import station
from mostar_graphs._stations import blocks
from mostar_graphs.verify import layers


def straightforward(adj):
    for root in range(len(adj)):
        yield list(layers(adj, root))


if __name__ == "__main__":
    args = (4, *station._quotient(4, tuple(blocks(260000, 4, 0))))
    methods = dict(cached=station._spheres, direct=straightforward)
    times = {key: [] for key in methods}
    reference = None
    for k in range(3):
        for key in (list(methods) if k % 2 == 0 else reversed(methods)):
            with patch.object(station, "_spheres", methods[key]):
                start = perf_counter()
                result = station._certify(*args)
                times[key].append(perf_counter()-start)
            if reference is not None and result != reference:
                raise RuntimeError("Different certificates")
            reference = result
    print(json.dumps(dict(n=260000, p=4, seed=0, python=platform.python_version(),
                          machine=platform.machine(), system=platform.system(),
                          groups=len(args[1]), seconds=times,
                          ratio=median(times["direct"])/median(times["cached"])), indent=2))
