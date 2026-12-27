# mostar-graphs

[ethduke](https://orcid.org/0009-0009-3990-3016) · [Code under MIT](LICENSE) · [Data and documentation under CC BY 4.0](LICENSE-CC-BY-4.0.txt)

Generate bipartite graphs with a specified Mostar index and diameter 4 or 11.
Calculate the exact index of a connected, simple, undirected graph.
The library ignores edge weights.

[Research article](https://ethduke.github.io/mostar-entropy.html) · [Benchmark methods](docs/BENCHMARK.md) · [Diameter 11 example](docs/RESEARCH-NOTE.md) · [Citation](CITATION.cff) · [Rights](NOTICE.md)

## How the index works

For each vertex, add the shortest distances to all other vertices.
For each edge, take the absolute difference between the two distance sums at its ends.
Add these differences to get the Mostar index.

![Two graphs with the same vertex degrees and distance sums have Mostar indices 4 and 8.](docs/pair.svg)

Each circle shows a distance sum. Each thick edge contributes 2. All other edges contribute 0.

## Install and check the library

Use Python 3.10 or later. Run these commands from the source directory.

```sh
python -m pip install .
mostar-graphs verify --cores
```

## Generate a graph

Set `n` to the number of vertices. Set `p` to the Mostar index.

```python
from mostar_graphs import generate, measure, pair

graph = generate(n=400, p=16, diameter=4, seed=0)
print(measure(graph))
# Stats(n=400, edges=10394, diameter=4, mostar=16)

a, b = pair("tiny")
print(measure(a).mostar, measure(b).mostar)
# 4 8

large = generate(n=260000, p=4, diameter=11, seed=0)
print(measure(large))
# Stats(n=260000, edges=4167801551, diameter=11, mostar=4)
```

| Diameter | Input limits | Result |
|---|---|---|
| 4 | Even `n ≥ 256` and even `16 ≤ p ≤ n/8` | NetworkX graph |
| [11](docs/STATIONS.md) | Sufficiently large even `n` and even `4 ≤ p ≤ 14` | Compact graph with a distance certificate |

The generator checks its results. It does not sample graphs uniformly.
A failed attempt does not prove that no such graph exists.

## Test a scoring algorithm

Use `census()` to read 5,015 connected bipartite graphs with 2 to 10 vertices.
Each graph has a reference index and diameter.
Use `measure(graph, method="native")` for the optional C++17 implementation on Linux or macOS.
This implementation accepts up to 10,000 vertices. Use `pack(graph)` to reuse the same edges.

## What changed when we used shared neighbors?

[Section 4 of ethduke’s preprint](https://ethduke.github.io/mostar-entropy.pdf#page=7) gives a distance calculation for bipartite graphs of diameter 4.
Two distinct vertices on the same side have distance 2 if they share a neighbor.
Otherwise, their distance is 4.
The library checks the distance conditions before it uses this method.

![ethduke shared neighbors and breadth-first search on four orders of the same 564-vertex graph](docs/rerun/shared-neighbors.svg)

The shared-neighbor method took less time on all 16 cyclic layouts in the Mac rerun.
In the [earlier test](docs/BENCHMARK.md), direct search won one of those comparisons.
The [separate 10,000-vertex test](docs/rerun/large.json) used two versions of the first adaptive scorer on packed edges.

## How does mostar-graphs compare with CGTea?

We checked 24 graphs with 68 to 564 vertices in four orders each.
The two programs returned the same index on all 96 layouts.
The mostar-graphs C++17 scorer took less time on every layout on the Mac.

![Mac rerun of the complete scorers. The time ratio is largest for trees and smallest for ladders.](docs/rerun/families.svg)

The comparison includes all differences between the programs.
For the three random orders, the geometric mean of the graph ratios was **38.94**.
The 95% bootstrap interval was **30.29–49.54**.
The interval describes variation with graph selection on this machine.

[New measurements](docs/RERUN.md) · [CSV](docs/rerun/calls.csv) · [Earlier two-computer test](docs/BENCHMARK.md) · [Reproduction instructions](docs/BENCHMARK.md#reproduce-the-results)
