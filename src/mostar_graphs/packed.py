"""Immutable topology snapshots and an optional, lazily built native scorer."""
from array import array
import ctypes as ct
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
import tempfile

import networkx as nx


class NativeUnavailable(RuntimeError):
    """The optional scorer could not be built or loaded."""


@dataclass(frozen=True, slots=True, init=False)
class PackedGraph:
    """Copy a NetworkX graph's topology once. Later edits do not affect it.

    Vertices are numbered in iteration order. Attributes and labels are not
    retained. Connectivity is checked by the scorer. No score is memoized.
    """

    n: int
    _data: bytes = field(repr=False)

    def __init__(self, graph):
        if not isinstance(graph, nx.Graph) or graph.is_directed() or graph.is_multigraph():
            raise ValueError("Expected a simple undirected NetworkX graph")
        if not 1 <= len(graph) <= 10_000:
            raise ValueError("Packed graphs support 1 through 10,000 vertices")
        index = {node: i for i, node in enumerate(graph)}
        edges = array("H")
        if edges.itemsize != 2:
            raise NativeUnavailable("Packing requires 16-bit unsigned shorts")
        append = edges.append
        for u, v in graph.edges:
            if u == v:
                raise ValueError("Expected a loopless graph")
            append(index[u])
            append(index[v])
        if sys.byteorder != "little":
            edges.byteswap()
        object.__setattr__(self, "n", len(index))
        object.__setattr__(self, "_data", edges.tobytes())

    def __len__(self):
        return self.n

    @property
    def nbytes(self):
        """Payload size in bytes, excluding Python object overhead."""
        return len(self._data)

    def number_of_edges(self):
        return self.nbytes // 4

    def to_networkx(self):
        """Return a fresh unweighted graph with labels 0 through n-1."""
        edges = array("H")
        edges.frombytes(self._data)
        if sys.byteorder != "little":
            edges.byteswap()
        vertices = iter(edges)
        graph = nx.Graph()
        graph.add_nodes_from(range(self.n))
        graph.add_edges_from(zip(vertices, vertices))
        return graph


def pack(graph):
    """Return an immutable snapshot or reuse an existing PackedGraph."""
    return graph if isinstance(graph, PackedGraph) else PackedGraph(graph)


@lru_cache(maxsize=1)
def _load():
    # Cache availability as well as success so auto does not retry compilation
    # for every input on a Python-only host.
    if sys.platform not in ("darwin", "linux"):
        return None, "Native scoring currently supports macOS and Linux"
    try:
        with tempfile.TemporaryDirectory(prefix="mostar-score-") as folder:
            target = Path(folder) / "score.so"
            subprocess.run(["c++", "-std=c++17", "-O3", "-DNDEBUG", "-fPIC", "-shared",
                            str(Path(__file__).with_name("_score.cpp")), "-o", str(target)],
                           check=True, capture_output=True, text=True, timeout=120)
            lib = ct.CDLL(str(target))
            fn = lib.mostar_score
            fn.argtypes = (ct.c_uint32, ct.c_size_t, ct.c_char_p)
            fn.restype = ct.c_int64
            fn.with_route = lib.mostar_score_route
            fn.with_route.argtypes = (*fn.argtypes, ct.POINTER(ct.c_uint32))
            fn.with_route.restype = ct.c_int64
            return fn, None
    except (OSError, AttributeError, subprocess.SubprocessError) as exc:
        details = getattr(exc, "stderr", None) or str(exc)
        return None, f"Cannot load native scorer. Check your C++17 compiler. {details}"


def _native(graph, route=None):
    fn, error = _load()
    if fn is None:
        raise NativeUnavailable(error)
    if route is None:
        value = fn(graph.n, graph.nbytes, graph._data)
    else:
        value = fn.with_route(graph.n, graph.nbytes, graph._data, ct.byref(route))
    if value == -2:
        raise MemoryError("Native scorer allocation failed")
    if value < 0:
        raise ValueError("Expected a connected, simple packed graph")
    # At n <= 10000, diameter fits in 16 bits and m*n is below 2**39.
    return value & 0xffff, value >> 16


def measure_native(graph):
    """Return (Stats, route) for one exact native call, including dispatch.

    The route is "tree", "interval", "biclique", "clique", "shared_neighbors", "bfs" or
    "trivial". NetworkX inputs are packed first. A nontrivial graph requires the optional C++17 backend.
    """
    from .metrics import Stats
    p = pack(graph)
    if p.n == 1:
        return Stats(1, 0, 0, 0), "trivial"
    route = ct.c_uint32()
    diameter, score = _native(p, route)
    return (Stats(p.n, p.number_of_edges(), diameter, score),
            {1: "tree", 2: "shared_neighbors", 3: "bfs", 4: "interval", 5: "biclique", 6: "clique"}[route.value])
