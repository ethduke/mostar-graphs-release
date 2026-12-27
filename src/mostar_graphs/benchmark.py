"""Readers for the bundled unmarked census and regression cases."""
import csv
import gzip
import json
from pathlib import Path

import networkx as nx

DATA = Path(__file__).resolve().parent / "data"


def census(n=None, p=None, diameter=None):
    """Yield fresh NetworkX graphs with exact labels stored in G.graph."""
    # Paper VI: the least positive index at diameter exactly four is six
    # for connected bipartite graphs. Do not apply this to other diameters.
    if diameter == 4 and p in (1, 2, 3, 4, 5):
        return
    with (DATA / "census.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            if any(val is not None and val != int(row[key])
                   for key, val in (("n", n), ("mostar", p), ("diameter", diameter))):
                continue
            G = nx.from_graph6_bytes(row.pop("graph6").encode())
            G.graph.update({k: int(v) for k, v in row.items()})
            yield G


def pair(name="tiny"):
    """Return the two graphs of the 'tiny' or 'cyclic' benchmark."""
    files = {"tiny": "tiny.g6", "cyclic": "pair.g6"}
    if name not in files:
        raise ValueError("Choose tiny or cyclic")
    return tuple(nx.read_graph6(DATA / files[name]))


def pair_metadata():
    """Return edge edits and exact positive edge costs for the cyclic pair."""
    return json.loads((DATA / "pair.json").read_text())


def core_case(w):
    """Return one augmented graph and targets. Temporary nodes have target None."""
    if type(w) is not int or not 2 <= w <= 7:
        raise ValueError("w must be an integer from 2 through 7")
    with gzip.open(DATA / "augmented.g6.gz", "rb") as f:
        G = nx.from_graph6_bytes(next(line for i, line in enumerate(f, 2) if i == w).strip())
    targets = {}
    with gzip.open(DATA / "targets.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            if int(row["w"]) == w:
                v = int(row["id"])
                G.nodes[v].update(family=row["family"], station=int(row["station"]),
                                  copy=int(row["copy"]), weight=int(row["weight"]))
                targets[v] = int(row["expected_sum"]) if row["expected_sum"] else None
    return G, targets
