"""Distance sums for packed, undirected, unweighted graph fixtures."""


def distance_sums(adjacency, targets):
    """Yield sums over a bitmask of vertices, allowing all vertices in paths."""
    for v, total, _ in distance_profiles(adjacency, targets):
        yield v, total


def distance_profiles(adjacency, targets):
    """Yield source, distance sum and eccentricity relative to targets.

    Each byte of the current frontier names a subset of eight vertices. Cache
    the union of their neighborhoods across sources and BFS levels. Disjoint
    groups are combined with bitwise OR, so no reached vertex counts twice.
    """
    width = (len(adjacency) + 7) // 8
    unions = [[0] * 256 for _ in range(width)]
    for v in range(len(adjacency)):
        if not (targets >> v) & 1:
            continue
        seen = front = 1 << v
        total = depth = 0
        while targets & ~seen:
            nxt = 0
            for i, subset in enumerate(front.to_bytes(width, "little")):
                if subset:
                    value = unions[i][subset]
                    if not value:
                        bits = subset
                        while bits:
                            bit = bits & -bits
                            value |= adjacency[8*i + bit.bit_length()-1]
                            bits ^= bit
                        unions[i][subset] = value
                    nxt |= value
            front = nxt & ~seen
            if not front:
                raise ValueError("Unreachable target")
            seen |= front
            depth += 1
            total += depth * (front & targets).bit_count()
        yield v, total, depth
