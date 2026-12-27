# Earlier two-computer comparison

[Release rerun and charts](RERUN.md) · [Original timed calls](timings.csv)

The tables below describe the earlier study. We keep its measurements separate from the release rerun.

The scorer receives the edges. It must recover the Mostar index without reading a target label.
The C++17 implementation also returns the diameter.
We compared the results with [CGTea](https://github.com/rostam/CGTea/blob/c8e341d809a581fb2c34ff17d814af09c564fe61/reports/MostarIndex.cpp) and an independent count from NetworkX shortest paths.
All indices agreed.

## Scope of the measurements

This archive includes 24 of 32 previously measured graphs.
We retained six complete families whose generators are available here.
We excluded two families because their generators are outside this release.
We selected the subset after timing and recalculated all summaries.
These results describe the retained inputs. They do not predict performance on arbitrary graphs.

* Complete balanced bipartite graphs, random 4-regular graphs, random labeled trees, ladders and barbells have 68, 148, 284 or 452 vertices.
* Cyclic graphs have 284, 348, 452 or 564 vertices. Each has diameter 4 and index 16.
* Each graph has its original order and three random orders. Each computer processed 96 layouts.
* The same team ran both tests. The Mac used arm64 and Apple Clang 21. The Linux VM used AMD EPYC 7763 and GCC 13.3.
* Both tests used C++17, `-O3 -DNDEBUG`, Boost 1.85 and NetworkX 3.5. See the [host records](timings.json) for exact versions.

## Comparison on the 72 shuffled layouts per computer

The table counts layouts where mostar-graphs took less time than each comparator.

| Comparator | Mac | Linux VM |
|---|---:|---:|
| CGTea | 72 of 72 | 72 of 72 |
| First adaptive C++ version | 37 of 72 | 31 of 72 |
| Queue-based breadth-first search | 67 of 72 | 59 of 72 |

| CGTea time divided by mostar-graphs time | Mac | Linux VM |
|---|---:|---:|
| Geometric mean over 24 graphs | 37.74 | 43.67 |
| Central 95% bootstrap interval | 29.28–48.11 | 33.84–55.62 |
| Observed range of graph medians | 1.94–733.64 | 2.63–968.70 |

For each layout, divide the median elapsed time for CGTea by the median for mostar-graphs.
For each graph, take the median ratio across its three shuffles.
Compute the geometric mean with equal weight per graph.
The intervals use 10,000 resamples of four graphs with replacement within each family, with seed 412601.
They show sensitivity to graph selection. They do not measure variation between computers or repeated process launches.

The main methods rotated their positions for eight single-threaded calls after one warm-up call.
We excluded compilation, generation, Python calls and conversion to native inputs.
We included internal adjacency construction and the CGTea string result check.
The [CSV file](timings.csv) gives elapsed nanoseconds, CPU ticks, clock frequency, call position and round.
The [JSON file](timings.json) also gives the compiler and processor for each host.
SHA-256 covers the sorted edge pairs. Each endpoint uses two bytes in little-endian order.

## What changed when we counted shared neighbors?

The CGTea comparison includes all differences between implementations.
We switched off the shared-neighbor method in the same C++ source.
The alternative uses breadth-first search (BFS). This test covers the four cyclic graphs in all four orders.

The shared-neighbor method reduced median time on 15 of 16 layouts on the Mac and all 16 on Linux.
The original order on the Mac took 0.603 ms with shared neighbors and 0.556 ms with BFS.
The disabled version ran last in each round. Small differences can depend on call order.

## A separate 10,000-vertex test

[Earlier measurements](large.json) cover one cyclic graph with 6,259,994 edges, index 16 and diameter 4.
We used seed 43 and the [first adaptive scorer](../tools/prior.cpp) on an arm64 Mac with Python 3.12.1, NetworkX 3.5 and Apple Clang 21.
The test alternated two builds of that scorer. It used one warm-up and three timed calls per build on packed edges.
The median decreased from 28.810 s (range 26.183–29.116) to 0.406 s (range 0.401–0.415).
These times exclude graph creation and packing. Both wall and process CPU times are in nanoseconds.
This digest covers rows of the adjacency matrix in graph order, with little-endian bits and byte padding per row.
This test did not compare CGTea or use the Linux VM.

## Reproduce the results

Install the library from the source directory. Use Python 3.12 and NetworkX 3.5 to reproduce graph order.
Run these commands with assertions enabled.

```sh
python -m unittest discover -s tests -v
mostar-graphs verify --cores
python tools/results.py --graphs
python tools/replay.py
```

The replay script checks the new measurements and both charts.
The results script checks the two raw files and regenerates all 96 inputs.
It computes the index directly from the distances to each endpoint.
The [driver](../tools/holdout.py) retains the original seed offsets and checks both scorer snapshots.
The gaps in the ordinal column preserve the original timing order.

To repeat the timing, supply an unmodified [CGTea checkout](https://github.com/rostam/CGTea/tree/c8e341d809a581fb2c34ff17d814af09c564fe61) and the directory that contains `boost/version.hpp`.
Use Boost 1.85.0. Set `CGTEA` and `BOOST` to these two directories. Choose a new output file.

```sh
python tools/holdout.py "$CGTEA" "$BOOST" run.jsonl
```

To repeat the separate large test, allow memory for over six million NetworkX edges.
The command compiles the two earlier scorer variants and checks their results.

```sh
python tools/large.py
```

For the diameter 11 benchmark, see the [separate research note](RESEARCH-NOTE.md).
