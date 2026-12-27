"""Replay the earlier 10,000-vertex comparison from the included source snapshot."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter_ns, process_time_ns, time_ns

from mostar_graphs import generate, pack

BASE = Path(__file__).resolve().parents[1]


def adjacency(graph):
    masks = {u: 1 << i for i, u in enumerate(graph)}
    size = (len(graph) + 7) // 8
    return b"".join(sum(masks[v] for v in graph[u]).to_bytes(size, "little") for u in graph)


def build(folder):
    raw = (BASE / "tools/prior.cpp").read_bytes()
    if sha256(raw).hexdigest() != "75ea83521fb1c54725860fe6a0220161f6d4979202fd1a09b7050044371b5ead":
        raise ValueError("Scorer checksum mismatch")
    code = raw.decode()
    gate = "bipartite && ecc <= 4 ? formula"
    if code.count(gate) != 1:
        raise ValueError("Unexpected formula gate")
    off = "static volatile bool use_formula = false;\n" + code.replace(gate, "use_formula && " + gate)
    result = {}
    for name, src in (("formula", code), ("direct", off)):
        path = folder / (name + ".cpp")
        path.write_text(src)
        lib = path.with_suffix(".so")
        subprocess.run(["c++", "-std=c++17", "-O3", "-DNDEBUG", "-fPIC", "-shared",
                        str(path), "-o", str(lib)], check=True)
        fn = ct.CDLL(str(lib)).mostar_score
        fn.argtypes = [ct.c_uint32, ct.c_size_t, ct.c_char_p]
        fn.restype = ct.c_int64
        result[name] = fn
    return result


def compare(methods, ref, g):
    if sha256(adjacency(g)).hexdigest() != ref["sha256"]:
        raise ValueError("Graph identity mismatch")
    p = pack(g)
    if p.number_of_edges() != ref["edges"]:
        raise ValueError("Wrong edge count")
    args = (p.n, p.nbytes, p._data)
    expected = (ref["p"] << 16) | ref["diameter"]
    wall, cpu = ({k: [] for k in methods} for _ in range(2))
    names = list(methods)
    for i in range(-1, 3):
        j = (i + ref["position"]) % 2
        for k in names[j:] + names[:j]:
            fn = methods[k]
            real = time_ns()
            process = process_time_ns()
            start = perf_counter_ns()
            value = fn(*args)
            elapsed = perf_counter_ns() - start
            used = process_time_ns() - process
            if (value != expected or elapsed <= 0 or
                    abs(time_ns()-real-elapsed) > max(100_000_000, .01*elapsed)):
                raise ValueError((k, p.n, value, expected, elapsed))
            if i >= 0:
                wall[k].append(elapsed)
                cpu[k].append(used)
    return dict(ref, wall=wall, cpu=cpu)


if __name__ == "__main__":
    ref = json.loads((BASE / "docs/large.json").read_text())
    with tempfile.TemporaryDirectory() as folder:
        methods = build(Path(folder))
        graph = generate(ref["n"], ref["p"], seed=ref["seed"])
        print(json.dumps(compare(methods, ref, graph)))
