# Verification benchmarks for mostar-graphs 0.2.0

[ethduke](https://orcid.org/0009-0009-3990-3016) · [Research article](https://ethduke.github.io/mostar-entropy.html) · [6,400 timed calls](rerun/calls.csv) · [Mac records](rerun/mac.jsonl) · [Linux records](rerun/linux.jsonl) · [Separate large test](rerun/large.json)

## Can the scorer recover the index from the edges?

All 96 layouts on each computer gave the same Mostar index with mostar-graphs, [CGTea](https://github.com/rostam/CGTea/blob/c8e341d809a581fb2c34ff17d814af09c564fe61/reports/MostarIndex.cpp) and a separate count from shortest paths.
Both computers used the same 24 graphs from six families, with 68 to 564 vertices.
The edge digests, reference scores, diameters and selected algorithms matched the [earlier records](BENCHMARK.md).
This repeat tests the same graphs. It does not add independent graph samples.

## Complete scorers on shuffled orders

We tested the original order and three shuffles per graph.
The tables below use only the 72 shuffled layouts on each computer.
A win means that mostar-graphs had the lower median elapsed time for that layout.
A ratio above 1 favors mostar-graphs.

| Comparator | Mac wins | Linux wins | Mac time ratio | Linux time ratio |
|---|---:|---:|---:|---:|
| CGTea | 72 of 72 | 72 of 72 | 38.94 | 41.74 |
| Earlier adaptive C++ scorer | 39 of 72 | 32 of 72 | 1.51 | 1.40 |
| Queue-based breadth-first search | 64 of 72 | 51 of 72 | 4.53 | 4.38 |

The current scorer also beat CGTea on all 24 original orders on each computer.
On Linux it beat the earlier adaptive scorer on fewer than half the shuffles.
Large gains on some layouts can raise the mean ratio even when most layouts take longer.

![Geometric mean time ratios and observed ranges for six graph families on both computers](rerun/families.svg)

| CGTea time divided by mostar-graphs time | Mac arm64 | Linux x86-64 VM |
|---|---:|---:|
| Geometric mean | 38.94 | 41.74 |
| Central 95% bootstrap interval | 30.29–49.54 | 33.88–51.38 |
| Observed range of graph medians | 1.99–695.19 | 2.46–628.24 |

For each order, we divided the comparator’s median elapsed time by the current scorer’s median.
For each graph, we used the median ratio over its three shuffles.
We gave each graph equal weight in the geometric mean.
For each of 10,000 bootstrap samples, we drew four graphs with replacement within each family. We used seed 412601.
The intervals measure sensitivity to graph selection. They do not describe variation across runs or machines.

## What does the paper contribute?

[Section 4](https://ethduke.github.io/mostar-entropy.pdf#page=7) gives the short-distance calculation for the cyclic construction.
For a bipartite graph of diameter 4, a common neighbor determines whether two distinct same-side vertices have distance 2 or 4.
The library checks the required bounds. It can then compute each vertex’s distance sum by counting neighbors and shared neighborhoods.
The enumeration theorem does not predict execution time.

**mostar-graphs · Shared neighbors (ours)** uses packed neighbor sets to implement the [distance sum from Section 4](../README.md#how-the-shortcut-works).
**Baseline · Packed BFS** uses [the same C++17 scorer with the shortcut disabled](../tools/holdout.py#L77-L86).
This control differs from the separate queue-based breadth-first search (BFS) in the first table.
The shared-neighbor method had the lower median on all 16 cyclic layouts per computer.
Across the 12 shuffled cyclic layouts, the observed BFS to shared-neighbor time ratios ranged from 1.20 to 1.30 on Mac and 2.00 to 5.06 on Linux.
Taking the median ratio across shuffles per graph, the geometric mean for the four graphs was 1.25 on Mac and 2.78 on Linux.
The earlier Mac run favored BFS on one layout. Small differences can change between runs.

![Four orders of the largest cyclic graph on both computers. The lower comparison uses a separate 10,000-vertex graph.](rerun/shared-neighbors.svg)

The primary methods rotated positions. The BFS control ran last in each round.
The complete CGTea comparison also includes tree, symmetry and other implementation differences.

## Separate check on 10,000 vertices

On the Mac, we reran the [earlier scorer](../tools/prior.cpp) with shared neighbors enabled and disabled.
The graph has 6,259,994 edges, diameter 4 and index 16. Its adjacency digest matched the original.
We used seed 43 and alternated the two builds on identical packed inputs.
The median of three timed calls after a warm-up was **0.383 s** with shared neighbors and **25.333 s** with the earlier scorer’s queue-based BFS.
CGTea was not part of this comparison.

## Reproduce the measurements

| Environment | Processor | Compiler | Python |
|---|---|---|---|
| macOS | arm64 | Apple Clang 21 | 3.12.1 |
| GitHub Actions, Ubuntu 24.04 VM | Intel Xeon Platinum 8370C, x86-64 | GCC 13.3 | 3.12.16 |

The same team ran both tests. Both used C++17, `-O3 -DNDEBUG`, NetworkX 3.5 and Boost 1.85.
See the [Linux verification run](https://github.com/ethduke/mostar-graphs-release/actions/runs/52141270836).
The [manual Linux workflow](../.github/workflows/holdout.yml) checks the Boost digest and the CGTea revision before timing.
The SHA-256 digest of the Linux JSONL file is `c32d9bc27368c5e17db791c1f3dc44a5595d673487e15293c9be119fa19761ea`.

For the comparison with CGTea, we used one thread.
We timed eight calls per method after one warm-up. We excluded generation, conversion and compilation.
Each call includes the result check. The CSV reports elapsed nanoseconds and CPU ticks separately.

Follow the [build and timing instructions](BENCHMARK.md#reproduce-the-results).
Run these commands from the project root to check the files and both figures.

```sh
python tools/results.py --graphs
python tools/replay.py
```

Use `python tools/replay.py --write` to regenerate the release CSV and charts from the raw measurements.
The native route is now `shared_neighbors`. The earlier records and scorer snapshots keep the original key `formula`.
The CSV calls the paired fallback `bfs_control`. The original JSONL calls it `disabled`.
The independent queue implementation uses `queue` in both files.
