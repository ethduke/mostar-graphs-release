# Release check for mostar-graphs 0.2.0rc3

[ethduke](https://orcid.org/0009-0009-3990-3016) · [Research article](https://ethduke.github.io/mostar-entropy.html) · [Raw calls](rerun/calls.csv) · [Mac records](rerun/mac.jsonl) · [Large graph](rerun/large.json)

## Can the scorer recover the index from the edges?

Yes, for all 96 layouts in this test. We regenerated 24 graphs from six families.
Each graph had its original order and three shuffled orders. Their sizes ranged from 68 to 564 vertices.
The edge digests, indices and diameters matched the [earlier records](BENCHMARK.md).
We kept the same graphs for this repeat. They are not a second independent sample.

The C++17 scorer and [CGTea](https://github.com/rostam/CGTea/blob/c8e341d809a581fb2c34ff17d814af09c564fe61/reports/MostarIndex.cpp) agreed with a separate shortest-path count.
The table counts layouts where mostar-graphs had a lower median elapsed time.

| Mac arm64, random orders | Layouts | Geometric mean of comparator time divided by current time |
|---|---:|---:|
| CGTea | 72 of 72 | 38.94 |
| Earlier adaptive C++ scorer | 39 of 72 | 1.51 |
| Queue-based breadth-first search | 64 of 72 | 4.53 |

![Graph-level ratios and ranges by family](rerun/families.svg)

For CGTea the graph medians ranged from 1.99 to 695.19.
The central 95% bootstrap interval for the geometric mean was 30.29–49.54.
We calculated a ratio of median elapsed times for each order. We took the median across three shuffles per graph.
We resampled the four graphs within each family 10,000 times with seed 412601.
This interval measures sensitivity to graph selection. It does not describe run-to-run noise or other computers.

## What does the paper contribute?

[Section 4](https://ethduke.github.io/mostar-entropy.pdf#page=7) gives the short-distance calculation for the cyclic construction.
For a bipartite graph of diameter 4, a common neighbor determines whether two distinct same-side vertices have distance 2 or 4.
The library checks the required bounds. It can then compute each vertex’s distance sum by counting neighbors and shared neighborhoods.
The enumeration theorem does not predict execution time.

We compared two builds of the same C++ scorer. One used **ethduke · shared neighbors**. The other used breadth-first search (BFS).
The shared-neighbor method had the lower median on all 16 cyclic layouts in this rerun.
The earlier Mac run favored BFS on one layout. Small differences can change between runs.

![Four orders of the largest cyclic graph. The lower comparison uses a separate 10,000-vertex graph.](rerun/shared-neighbors.svg)

The primary methods rotated positions. The BFS control ran last in each round.
The complete CGTea comparison also includes tree, symmetry and other implementation differences.

## Separate check on 10,000 vertices

We reran the [earlier scorer](../tools/prior.cpp) with shared neighbors enabled and disabled.
The graph has 6,259,994 edges, diameter 4 and index 16. Its adjacency digest matched the original.
We used seed 43 and alternated the two builds on identical packed inputs.
The median of three timed calls after a warm-up was **0.383 s** with shared neighbors and **25.333 s** with BFS.
CGTea was not part of this comparison.

## Reproduce the measurements

We used macOS arm64, Apple Clang 21, C++17, Python 3.12.1, NetworkX 3.5 and Boost 1.85.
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
