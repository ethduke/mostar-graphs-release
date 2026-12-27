# mostar-graphs

[**Version 0.2.0**](https://github.com/ethduke/mostar-graphs-release/releases/tag/v0.2.0) · [Benchmark results](docs/RERUN.md) · [6,400 timed calls](docs/rerun/calls.csv)

[ethduke](https://orcid.org/0009-0009-3990-3016) · [Code under MIT](LICENSE) · [Data and documentation under CC BY 4.0](LICENSE-CC-BY-4.0.txt)

Generate bipartite graphs with a specified Mostar index and diameter 4 or 11.
Calculate the exact index of a connected, simple, undirected graph.
The library ignores edge weights.

[alphaXiv preprint](https://www.alphaxiv.org/abs/2612.bipartite-graphs-sublinear-mostar-index) · [Research article](https://ethduke.github.io/mostar-entropy.html) · [Diameter 11 example](docs/RESEARCH-NOTE.md) · [Citation](CITATION.cff) · [Rights](NOTICE.md)

## A test for sampling algorithms

The [diameter 11 example](docs/RESEARCH-NOTE.md) uses the construction in Section 3 of the preprint.
Only two of its 4,167,801,551 edges contribute to the index.
Use the compact graph to check if a sampling algorithm misses these edges and returns 0.
The exact answer is 4.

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

We compared this method with breadth-first search (BFS) in the same C++17 scorer.
Counting shared neighbors reduced the median time on all 16 cyclic layouts on each computer.
Across the four cyclic graphs, the geometric mean of the BFS time divided by shared-neighbor time was **1.25 on Mac** and **2.78 on Linux**.
We used the median ratio over three shuffles per graph.
The BFS control ran last in each round.
In the [earlier test](docs/BENCHMARK.md), BFS took less time on one Mac layout.

![Median times for four orders of the same 564-vertex graph on a Mac and a Linux VM. The separate large test used only the Mac.](docs/rerun/shared-neighbors.svg)

The [10,000-vertex test](docs/rerun/large.json) compared two builds of the first adaptive scorer on packed edges.
It ran on the Mac only. CGTea was outside this test.

## How does mostar-graphs compare with CGTea?

[CGTea’s C++ report](https://github.com/rostam/CGTea/blob/c8e341d809a581fb2c34ff17d814af09c564fe61/reports/MostarIndex.cpp) computes all distances with Floyd–Warshall.
It then checks every vertex for each edge.
[Our C++17 scorer](src/mostar_graphs) uses distance sums.
It can use subtree sizes on trees, shared neighbors on suitable bipartite graphs, or BFS.

The table shows median milliseconds for the 564-vertex graph above in its original order.
Each method ran eight times after one warm-up.

| Method | Mac arm64 | Linux x86-64 VM |
|---|---:|---:|
| CGTea | 76.207 | 109.324 |
| Queue-based BFS | 6.576 | 9.388 |
| mostar-graphs with shared neighbors disabled | 0.530 | 1.638 |
| **mostar-graphs v0.2.0** | **0.506** | **0.464** |

We tested 24 graphs from six families with 68 to 564 vertices in four orders each.
Both programs and a separate shortest-path check agreed on all 96 layouts per computer.

| Measurement | Mac arm64 | Linux x86-64 VM |
|---|---:|---:|
| Lower median time than CGTea | 96 of 96 | 96 of 96 |
| Lower median time than queue-based BFS, shuffled orders only | 64 of 72 | 51 of 72 |
| Lower median time than our earlier adaptive scorer, shuffled orders only | 39 of 72 | 32 of 72 |
| CGTea time divided by mostar-graphs time, geometric mean over shuffled graphs | 38.94 | 41.74 |
| 95% bootstrap interval | 30.29–49.54 | 33.88–51.38 |

![CGTea time ratios by graph family on both computers. The largest ratio was for trees on Mac and cyclic graphs on Linux.](docs/rerun/families.svg)

The earlier adaptive scorer still won most Linux shuffles.
The CGTea ratios compare the complete scorers. They include other algorithm and implementation differences.
For each graph, we used the median ratio across three shuffled orders.
The intervals describe variation with graph selection.
We excluded generation, input conversion and compilation.

[Linux CGTea run](https://github.com/ethduke/mostar-graphs-release/actions/runs/52141270836) · [Package checks](https://github.com/ethduke/mostar-graphs-release/actions/workflows/test.yml) · [Methods and measurements](docs/RERUN.md) · [Mac records](docs/rerun/mac.jsonl) · [Linux records](docs/rerun/linux.jsonl) · [Earlier study](docs/BENCHMARK.md) · [Reproduction instructions](docs/BENCHMARK.md#reproduce-the-results)
