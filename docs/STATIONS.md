# From the station construction to a finite graph

[Research note](RESEARCH-NOTE.md) · [Generator](../src/mostar_graphs/_stations.py) · [Distance certificate](../src/mostar_graphs/station.py)

## Construction

For p = 2w, w = 2,…,7, set u = floor(w/2), v = ceil(w/2), d = v−u. The number of real core vertices is 3402+3w. Solve n = 3402+3w+2m+d for m. The block orders are m+d and m. The core comes from the [preprint](https://www.alphaxiv.org/abs/2612.bipartite-graphs-sublinear-mostar-index), §3.1. Remove both temporary vertices and all their edges. Neither is a vertex of the finished graph.

1. Use the paper's twelve (w, parity of m) cases. Choose t nearest m/4 in the required residue modulo 124. Compute the flag and channel totals, adjust the left-minus-right difference of Q channel zero by W/62, and check both blocks have the same positive margin deficit D.
2. Write D = ab+c with a = floor(√D), b = floor(D/a). Exceptional left rows use a copies of one permutation and one copy of another. Right rows use b copies of the second and c of the first. These permutations are disjoint and meet every grid line. Exactly ab+c opposite row pairs miss, each at distance eleven. Regular lines on opposite ends start with horizontal and vertical lines of a 5×5 grid. Pad only eligible regular lines in seeded cyclic intervals. Spread flags over every base column class. The masks specify contacts with all local terminal copies of each selected channel.
3. The proof permits many dense fills. This implementation uses a particular structured subfamily. Subdivide each population into seven classes. Fully join each row class i to column classes i+{0,1,3} modulo 7. Since the differences of these three residues cover all seven residues, every two row classes share a column class and conversely. Group together consecutive copies with common contacts, class and ordinary degree. The bound on group count comes from using a bounded number of interval cuts per channel.
4. Subtract the forced edges. Route remaining row-group supplies to column-group demands by integral maximum flow, with capacity equal to the product of group sizes. Require the full demand to be met. The theorem does not imply that every finite size permits this particular fill. Every output is checked.

## Exact representation of a partially filled rectangle

For h rows, k columns and f edges with 0 ≤ f ≤ hk, use slots 0 through f−1. Write f = qh+r. In cyclic row order starting at offset r0, give the first r rows q+1 consecutive slots each and all others q slots each. Assign slot z to column (c0+z) mod k. No row has more than k slots, so it cannot repeat a neighbor. The columns likewise receive floor(f/k) or ceil(f/k) slots.

Each rectangle advances both offsets by f modulo the respective group sizes. Across adjacent rectangles the extra degrees therefore rotate continuously. When a group's total equals its size times the required degree, every copy gets that degree. The checker verifies the offsets, capacities, absence of duplicate tiles and all totals. Inverse slot arithmetic supports column queries without an expanded transpose.

## Why the certificate covers every vertex

Divide the graph into groups, treating each core vertex as a singleton. Construct two auxiliary graphs. In one delete every partial rectangle. In the other complete every partial rectangle. The actual graph lies between them by edge inclusion. In either extreme, vertices of each group are independent and have identical neighborhoods. For distinct groups the distance between any two copies equals the distance in the quotient, because each quotient path lifts through complete joins. Two distinct copies of one group have distance two via a complete neighbor.

Run BFS from every group in both quotients. Require identical distance layers except for opposite groups of a partial rectangle, where the deletion distance must be three and completion distance one. The complete-edge graph is connected and bipartite, and partial rectangles connect opposite sides. A partial nonedge therefore has distance exactly three by parity. A present edge has distance one. These observations determine every distance without trusting the requested score or the paper's tabulated transmissions.

For a group i of size sᵢ, its deletion transmission equals 2(sᵢ−1) plus the sum of sⱼ times the deletion distance over all other groups j. Subtract twice the per-copy partial degree. The rotation check makes this correction identical for all copies. Sum absolute transmission differences times actual edge multiplicities, and require the result to equal p. Both extrema must agree in eccentricity at every group and attain diameter eleven. This is a finite check of the supplied graph. It does not verify the theorem's entropy bounds.

## Storage and checks

The record format `mostar-station-1` stores the order, index, ordered row and column groups, and all nonempty tiles of the two ordinary blocks. Group fields are size, channel mask, flag, degree and Fano label. Tile fields are row group, column group, count, row offset and column offset. Core IDs follow the packaged target table after removal of the last two vertices. Remaining IDs run through left rows, left columns, right rows and right columns in record order. Keep the [core and target data](../src/mostar_graphs/data) with the reader.

```python
import gzip
from mostar_graphs import StationGraph

with gzip.open("examples/diameter11-p4.json.gz", "rt") as f:
    graph = StationGraph.from_json(f.read())
print(graph.stats)
```

The [explicit-source check](../tools/check_stations.py) visits actual vertex IDs, discovering complete neighborhoods in batches and expanding mixed neighborhoods when necessary. It uses neither bounding quotient search nor their transmission formula. It shares the encoded graph and neighbor routines, so it is an internal cross-check. Tests also exhaust small slot rectangles in both directions and check a deliberately corrupted record.
