# mostar-graphs

**C++17 backend for exact Mostar scores · Python API for constrained graph generation**

[Run the C++17 scorer](#run-the-c17-scorer) · [C++ source](src/mostar_graphs/_score.cpp) · [Compare with CGTea](#how-does-mostar-graphs-compare-with-cgtea) · [Interactive benchmark](https://huggingface.co/spaces/ethduke/mostar-graphs-benchmarks) · [Two edges out of four billion](https://ethduke.github.io/mostar-graphs/)

Use this research library to generate bipartite graphs with a specified Mostar index and diameter 4 or 11.
Score connected, simple, undirected graphs. The library ignores edge weights.

| Task | Implementation | Example |
|---|---|---|
| Compute a score from packed edges | [C++17 backend](src/mostar_graphs/_score.cpp) for up to 10,000 vertices | [Compare 24 graphs with CGTea](docs/RERUN.md) |
| Generate and verify a compact diameter-11 graph | [Python generator and distance certificate](docs/STATIONS.md) | [260,000 vertices and an index of 4](docs/RESEARCH-NOTE.md) |

## Run the C++17 scorer

Use Python 3.10 or later. For native scoring on Linux or macOS, provide a C++17 compiler named `c++` on your path.
Run these commands from the source directory.

```sh
python -m pip install .
mostar-graphs verify --cores
```

Pack the edges once. Call `measure_native` to get the exact score and the method that the backend selected.

```python
from mostar_graphs import generate, measure_native, pack

graph = generate(n=400, p=16, diameter=4, seed=0)
packed = pack(graph)
stats, method = measure_native(packed)
print(stats, method)
# Stats(n=400, edges=10394, diameter=4, mostar=16) shared_neighbors
```

The first native call compiles and loads the scorer. Reuse `packed` for repeated calls.
The [benchmark timings](docs/RERUN.md) exclude compilation, graph generation and packing.
The Python generator and verifier also work without a C++ compiler.

## A test for sampling algorithms

The [diameter 11 example](docs/RESEARCH-NOTE.md) uses the construction in Section 3 of the preprint.
Only two of its 4,167,801,551 edges contribute to the index.
Use the compact graph to check if a sampling algorithm misses these edges and returns 0.
The exact answer is 4.

![Only two edges connect groups with different distance sums. Each contributes two to the Mostar index. All 4,167,801,549 other edges contribute zero.](docs/two-edges.svg)

Blue and teal distinguish the two distance sums in this graph. Each red edge joins vertices with sums of 1,494,968 and 1,494,970.
Their difference is 2. The two red edges contribute 4 in total.
[Change the sample size in the Space](https://huggingface.co/spaces/ethduke/mostar-graphs-benchmarks) to see the probability of missing both.

## How the index works

For each vertex, add the shortest distances to all other vertices.
For each edge, take the absolute difference between the two distance sums at its ends.
Add these differences to get the Mostar index.
This works because the distances from any vertex to the two ends of an edge differ by at most one.
Each vertex contributes +1, 0 or −1 to the difference before we take its absolute value.

![Two graphs with the same vertex degrees and distance sums have Mostar indices 4 and 8.](docs/pair.svg)

Each circle shows a distance sum. Each thick edge contributes 2. All other edges contribute 0.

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
Use `measure(graph, method="native")` to request the C++17 scorer when you only need the graph statistics.

## How the C++17 backend selects a method

The backend checks the graph structure. It can count subtree sizes on trees, use shared neighbors on suitable bipartite graphs, or run breadth-first search (BFS).

**Shared neighbors** is our [C++17 implementation](src/mostar_graphs/_score.cpp#L110-L169) of the distance calculation in [Section 4 of ethduke’s preprint](https://ethduke.github.io/mostar-entropy.pdf#page=7).
**Packed BFS** is the same scorer with this shortcut disabled.
Both compute the exact Mostar index.
The preprint counts graphs. The timings below measure our implementation.

### How the shortcut works

Consider a bipartite graph of diameter 4 with $N$ vertices on each side.
Two distinct vertices on the same side are 2 steps apart if they share a neighbor and 4 otherwise.
On opposite sides, the distance is 1 for neighbors and 3 for all other pairs.

Let $m_x$ count the other vertices on the same side as $x$ that share no neighbor with $x$.
Section 4 gives the sum of distances from $x$ as

$$T(x) = 5N - 2 - 2(\deg(x) - m_x).$$

Our code combines neighbor sets as bitsets and counts the missing vertices.
It checks the distance bounds before accepting the result.
If this check fails, the scorer falls back to breadth-first search (BFS).

### What changed when we enabled the shortcut?

The blue circles show our shared-neighbor method. The open squares show our [packed BFS baseline](src/mostar_graphs/_score.cpp#L249-L255).
Counting shared neighbors reduced the median time on all 16 cyclic layouts on each computer.
Across the four cyclic graphs, the geometric mean of the BFS time divided by shared-neighbor time was **1.25 on Mac** and **2.78 on Linux**.
We used the median ratio over three shuffles per graph.
The BFS control ran last in each round.
In the [earlier test](docs/BENCHMARK.md), BFS took less time on one Mac layout.

![mostar-graphs shared neighbors (ours) versus packed BFS. Original order, 564 vertices, Mac 0.506 vs 0.530 ms and Linux 0.464 vs 1.638 ms.](docs/rerun/shared-neighbors.svg)

The [10,000-vertex test](docs/rerun/large.json) compared two builds of the first adaptive scorer on packed edges.
On the Mac, the median of three calls was **0.383 s with shared neighbors** and **25.333 s with [queue BFS](tools/prior.cpp#L173)**.
This separate test used one graph and a different BFS implementation. It did not include CGTea.

## How does mostar-graphs compare with CGTea?

[CGTea’s C++ report](https://github.com/rostam/CGTea/blob/c8e341d809a581fb2c34ff17d814af09c564fe61/reports/MostarIndex.cpp) computes all distances with Floyd–Warshall.
It then checks every vertex for each edge.
[Our C++17 scorer](src/mostar_graphs/_score.cpp#L377-L418) selects a method for each input. This comparison includes all implementation differences.

The table shows median milliseconds for the 564-vertex graph above in its original order.
We timed eight native calls per method after one warm-up. These times exclude Python input conversion.

| Method | Mac arm64 | Linux x86-64 VM |
|---|---:|---:|
| CGTea | 76.207 | 109.324 |
| Separate queue-based BFS | 6.576 | 9.388 |
| mostar-graphs · Packed BFS (shortcut off) | 0.530 | 1.638 |
| mostar-graphs v0.2.0 · Shared neighbors (ours) | 0.506 | 0.464 |
| mostar-graphs · Earlier adaptive scorer | 0.490 | 0.444 |

The earlier adaptive scorer was fastest on this input on both computers.
The separate queue implementation processes vertices one by one. Packed BFS processes sets of vertices in parallel within a machine word.

After the [earlier study](docs/BENCHMARK.md#scope-of-the-measurements), we retained 24 of 32 graphs from six families whose generators are in this release.
We reran those 24 graphs with 68 to 564 vertices in four orders each.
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
The CGTea ratios include all differences between the scorers. Only the four cyclic graphs used the shared-neighbor shortcut.
For each graph, we used the median ratio across three shuffled orders.
The intervals describe variation with graph selection.
We excluded generation, input conversion and compilation.

[Linux CGTea run](https://github.com/ethduke/mostar-graphs-release/actions/runs/52141270836) · [Package checks](https://github.com/ethduke/mostar-graphs-release/actions/workflows/test.yml) · [Methods and measurements](docs/RERUN.md) · [Mac records](docs/rerun/mac.jsonl) · [Linux records](docs/rerun/linux.jsonl) · [Earlier study](docs/BENCHMARK.md) · [Reproduction instructions](docs/BENCHMARK.md#reproduce-the-results)

## Release and citation

[**Version 0.2.0**](https://github.com/ethduke/mostar-graphs-release/releases/tag/v0.2.0) · [Zenodo DOI · 10.5281/zenodo.25700192](https://doi.org/10.5281/zenodo.25700192) · [Benchmark results](docs/RERUN.md) · [6,400 timed calls](docs/rerun/calls.csv)

[ethduke](https://orcid.org/0009-0009-3990-3016) · [Code under MIT](LICENSE) · [Data and documentation under CC BY 4.0](LICENSE-CC-BY-4.0.txt)

[alphaXiv preprint](https://www.alphaxiv.org/abs/2612.bipartite-graphs-sublinear-mostar-index) · [Enumeration paper and proof guide](https://ethduke.github.io/mostar-entropy.html) · [Diameter 11 example](docs/RESEARCH-NOTE.md) · [Citation](CITATION.cff) · [Rights](NOTICE.md)
