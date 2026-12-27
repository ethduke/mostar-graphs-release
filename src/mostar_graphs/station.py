"""Compact exact graphs with a two-sided shortest-path certificate."""
import csv
import gzip
import json
from bisect import bisect_right
from dataclasses import astuple
from functools import lru_cache
from itertools import accumulate

from ._stations import Group, Tile, blocks, require
from .benchmark import DATA
from .metrics import Stats
from .verify import decode, vertices


@lru_cache(maxsize=2)
def _core(p):
    # Use the actual core adjacency, discarding both temporary traversal nodes.
    w = p//2
    size = 3402 + 3*w
    with gzip.open(DATA / "augmented.g6.gz") as f:
        packed = decode(next(line for i, line in enumerate(f, 2) if i == w))
    require(len(packed) == size+2, "Bad augmented order")
    core = tuple(x & ((1 << size)-1) for x in packed[:size])
    terminals = {}
    side = []
    with gzip.open(DATA / "targets.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            if int(row["w"]) != w or row["family"] == "d":
                continue
            i, family = int(row["station"]), row["family"]
            side.append((i % 2) ^ (family == "Q"))
            if i in (0, 7):
                key = (i//7, family, int(row["copy"]) % 25)
                terminals[key] = terminals.get(key, 0) | (1 << int(row["id"]))
    return core, terminals, tuple(side)


def _quotient(p, parts):
    core, terminals, sides = _core(p)
    adjacency = list(core)
    colors = list(sides)
    sizes = [1]*len(core)
    partial = {}
    for end, (rows, cols, tiles) in enumerate(parts):
        start = len(sizes)
        for kind, groups in enumerate((rows, cols)):
            for g in groups:
                require(g.size > 0 and 0 < g.channels < 1 << 25, "Invalid group")
                require(not g.flag or kind == 1, "A row cannot select Y")
                incident = 0
                for j in vertices(g.channels):
                    incident |= terminals[end, "P" if kind else "Q", j]
                if g.flag:
                    incident |= terminals[end, "Y", 0]
                for v in vertices(incident):
                    adjacency[v] |= 1 << len(sizes)
                adjacency.append(incident)
                sizes.append(g.size)
                colors.append(end ^ kind)
        # Cumulative counts prove that all surplus slots rotate, so every
        # vertex in each group receives the same total ordinary degree.
        totals = [0]*(len(rows)+len(cols))
        used = set()
        for tile in tiles:
            i, j = tile.row, tile.col
            require(0 <= i < len(rows) and 0 <= j < len(cols), "Invalid tile index")
            require((i,j) not in used, "Repeated tile")
            used.add((i,j))
            h, k = rows[i].size, cols[j].size
            j += len(rows)
            require(0 < tile.count <= h*k and tile.r0 == totals[i] % h
                    and tile.c0 == totals[j] % k, "Invalid tile flow or rotation")
            totals[i] += tile.count
            totals[j] += tile.count
            a, b = start+i, start+j
            if tile.count == h*k:
                adjacency[a] |= 1 << b
                adjacency[b] |= 1 << a
            else:
                partial[a,b] = tile
        require(totals == [g.size*g.degree for g in rows+cols], "Degree mismatch")
    masks = [sum(1 << i for i, c in enumerate(colors) if c == j) for j in (0, 1)]
    require(all(adj and not adj & masks[colors[i]] for i, adj in enumerate(adjacency)),
            "Invalid complete-edge skeleton")
    return tuple(sizes), tuple(adjacency), partial


def _spheres(adj):
    """All-source quotient BFS. Cache frontier unions one byte at a time."""
    width = (len(adj)+7)//8
    table = [[0]*256 for _ in range(width)]
    for root in range(len(adj)):
        front = seen = 1 << root
        levels = [front]
        while seen.bit_count() < len(adj):
            nxt = 0
            for i, subset in enumerate(front.to_bytes(width, "little")):
                if subset:
                    value = table[i][subset]
                    if not value:
                        for j in vertices(subset):
                            value |= adj[8*i+j]
                        table[i][subset] = value
                    nxt |= value
            front = nxt & ~seen
            require(front and len(levels) <= 11, "Disconnected or excessive diameter")
            levels.append(front)
            seen |= front
        yield levels


def _certify(p, sizes, skeleton, partial):
    # Delete or complete every mixed rectangle. Both extremes have exact
    # quotient distances because their groups are independent twin sets.
    extra = [0]*len(sizes)
    incident = [0]*len(sizes)
    for (a,b), tile in partial.items():
        extra[a] |= 1 << b
        extra[b] |= 1 << a
        incident[a] += tile.count
        incident[b] += tile.count
    upper = tuple(x | y for x,y in zip(skeleton, extra))
    core_size = 3402 + 3*(p//2)
    singleton = (1 << core_size)-1
    weights = sizes[core_size:]
    sums = []
    diameter = 0
    for i, (far, near) in enumerate(zip(_spheres(skeleton), _spheres(upper), strict=True)):
        # All differences must be exactly 3 -> 1 between directly mixed groups.
        require(len(far) == len(near), "Distance bounds differ in eccentricity")
        for d, (x,y) in enumerate(zip(far, near)):
            require(x ^ y == (extra[i] if d in (1, 3) else 0),
                    "Uncertified distance change")
        require(not extra[i] or (len(far) >= 4 and far[3] & extra[i] == extra[i]),
                "Mixed endpoints lack a three-step path")
        diameter = max(diameter, len(far)-1)
        # Copies of the source are at distance two via a complete neighbor.
        total = 2*(sizes[i]-1)
        for d, level in enumerate(far[1:], 1):
            count = (level & singleton).bit_count()
            count += sum(weights[j] for j in vertices(level >> core_size))
            total += d*count
        require(incident[i] % sizes[i] == 0, "Unequal partial degrees")
        sums.append(total - 2*(incident[i]//sizes[i]))
    twice_edges = sum(incident)
    score = 0
    for i, mask in enumerate(skeleton):
        # Core groups have multiplicity one. Aggregate edges at each level.
        twice_edges += sizes[i]*((mask & singleton).bit_count()
                           + sum(weights[j] for j in vertices(mask >> core_size)))
    edges = twice_edges//2
    levels = {}
    for i,t in enumerate(sums):
        levels[t] = levels.get(t, 0) | (1 << i)
    for i, mask in enumerate(skeleton):
        for j in vertices(mask & ~levels[sums[i]]):
            if i < j:
                score += sizes[i]*sizes[j]*abs(sums[i]-sums[j])
    score += sum(tile.count*abs(sums[i]-sums[j]) for (i,j),tile in partial.items())
    require(diameter == 11 and score == p, "Failed diameter or Mostar check")
    return Stats(sum(sizes), edges, diameter, score), tuple(sums)


class StationGraph:
    """Complete graph instance stored as dense rectangles and cyclic slots.

    Vertex IDs are zero-based. Use neighbors(), has_edge(), degree() or edges()
    to access actual edges without expanding the graph in NetworkX.
    """
    def __init__(self, n, p, parts):
        if (type(n) is not int or n <= 0 or n % 2 or type(p) is not int
                or p not in range(4, 15, 2) or len(parts) != 2):
            raise ValueError("Invalid station parameters")
        for rows, cols, tiles in parts:
            if not rows or not cols:
                raise ValueError("Empty station block")
            for g in rows+cols:
                if type(g.flag) is not bool or any(type(v) is not int for v in
                        (g.size, g.channels, g.degree, g.color)):
                    raise ValueError("Invalid station group")
            if any(type(v) is not int for t in tiles for v in
                   (t.row, t.col, t.count, t.r0, t.c0)):
                raise ValueError("Noninteger tile")
        self._parts = parts
        self._sizes, self._adj, self._mixed = _quotient(p, parts)
        self._starts = tuple(accumulate(self._sizes, initial=0))
        require(self._starts[-1] == n, "Wrong graph order")
        self._stats, self._sums = _certify(p, self._sizes, self._adj, self._mixed)
        self._touching = {}
        for a,b in self._mixed:
            self._touching.setdefault(a, []).append((a,b))
            self._touching.setdefault(b, []).append((a,b))

    @property
    def stats(self):
        return self._stats

    def __len__(self):
        return self._stats.n

    def __iter__(self):
        return iter(range(len(self)))

    def number_of_nodes(self):
        return len(self)

    def number_of_edges(self):
        return self._stats.edges

    def _locate(self, v):
        if type(v) is not int or not 0 <= v < len(self):
            raise IndexError(v)
        return bisect_right(self._starts, v)-1

    def transmission(self, v):
        return self._sums[self._locate(v)]

    def has_edge(self, u, v):
        i, j = self._locate(u), self._locate(v)
        if i > j:
            i, j, u, v = j, i, v, u
        if self._adj[i] >> j & 1:
            return True
        tile = self._mixed.get((i, j))
        if tile is None:
            return False
        start, count = tile.span(u-self._starts[i], self._sizes[i])
        return (v-self._starts[j]-tile.c0-start) % self._sizes[j] < count

    def neighbors(self, v):
        i = self._locate(v)
        for j in vertices(self._adj[i]):
            yield from range(self._starts[j], self._starts[j+1])
        for a,b in self._touching.get(i, ()):
            tile = self._mixed[a,b]
            h, k = self._sizes[a], self._sizes[b]
            if a == i:
                start, length = tile.span(v-self._starts[a], h)
                for z in range(start, start+length):
                    yield self._starts[b] + (tile.c0+z) % k
            else:
                first = (v-self._starts[b]-tile.c0) % k
                for z in range(first, tile.count, k):
                    yield self._starts[a] + tile.row_at(z, h)

    def degree(self, v):
        i = self._locate(v)
        extra = sum(self._mixed[key].count for key in self._touching.get(i, ()))
        return sum(self._sizes[j] for j in vertices(self._adj[i])) + extra//self._sizes[i]

    def edges(self):
        for v in self:
            for u in self.neighbors(v):
                if v < u:
                    yield v, u

    def positive_edges(self):
        """Exactly the nonzero (u, v, cost) triples, computed from transmissions."""
        for i, mask in enumerate(self._adj):
            for j in vertices(mask):
                if i < j and self._sums[i] != self._sums[j]:
                    for u in range(self._starts[i], self._starts[i+1]):
                        for v in range(self._starts[j], self._starts[j+1]):
                            yield u, v, abs(self._sums[i]-self._sums[j])
        for (i,j), tile in self._mixed.items():
            if self._sums[i] != self._sums[j]:
                for k in range(tile.count):
                    yield (self._starts[i]+tile.row_at(k, self._sizes[i]),
                           self._starts[j]+(tile.c0+k) % self._sizes[j],
                           abs(self._sums[i]-self._sums[j]))

    def to_json(self):
        """Serialize every block and rotation. The six fixed cores ship with the reader."""
        data = dict(format="mostar-station-1", n=len(self), p=self.stats.mostar,
                    blocks=[[[astuple(g) for g in section] for section in part]
                            for part in self._parts])
        return json.dumps(data, separators=(",", ":"))

    @classmethod
    def from_json(cls, text):
        """Reconstruct and re-certify a compact graph. No RNG or solver needed."""
        data = json.loads(text)
        if data["format"] != "mostar-station-1":
            raise ValueError("Unknown station format")
        parts = tuple((tuple(Group(*x) for x in rows), tuple(Group(*x) for x in cols),
                       tuple(Tile(*x) for x in tiles)) for rows,cols,tiles in data["blocks"])
        return cls(data["n"], data["p"], parts)


def station_graph(n, p, *, seed=0):
    """Construct and certify one diameter-eleven graph for even p from 4 to 14."""
    return StationGraph(n, p, tuple(blocks(n, p, seed)))
