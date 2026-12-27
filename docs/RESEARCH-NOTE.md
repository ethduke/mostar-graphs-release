# Constructing a graph with four units of imbalance across 4.17 billion edges

**ethduke · Research software note · 26 December 2026**

[Run the example](../README.md) · [Algorithm and certificate](STATIONS.md) · [Measurements](station-trials.json) · [Source of the theorem](https://www.alphaxiv.org/abs/2612.bipartite-graphs-sublinear-mostar-index)

## Summary

Take an edge in a connected graph. Count the vertices closer to each of its two ends. The absolute difference is the edge's imbalance. Summing over edges gives the Mostar index. One benchmark generated here has 260,000 vertices and 4,167,801,551 edges. All but two edges split the votes evenly. Each exceptional edge contributes two. The greatest distance between vertices is eleven.

This example uses the full construction in §3 of the preprint, including both ordinary blocks. It is available as a [saved graph](../examples/diameter11-p4.json.gz). Software can reproduce the graph, inspect any adjacency and certify its aggregate score without first allocating billions of edge objects.

## Statement of need

Graph-algorithm researchers need known answers on cases where almost every edge appears balanced. In the example, uniformly inspecting 1,000 edges independently with replacement misses both positive edges with probability (1−2/4,167,801,551)^1000, approximately 99.999952%. This makes a useful negative control for an estimator that reports perfect balance whenever every inspected edge has zero contribution. This calculation concerns that sampling rule only.

A second use is testing algorithms for the inverse problem. A solver receives order, diameter and score and must return a valid graph. A checked example establishes feasibility at that input. Matching one target alone says little about how diversely a solver samples.

## State of the field and scope of novelty

| Reference or tool | Question or capability | Contribution here |
|---|---|---|
| [Došlić et al. (2018)](https://doi.org/10.1007/s10910-018-0928-z) | Defines the invariant | Uses the existing definition and exact edge contributions |
| [Alizadeh et al., Problem 6](https://arxiv.org/pdf/2312.13083v1#page=15) | Which integers can bipartite graphs realize? | Constructs explicit witnesses for specified orders and diameter eleven |
| [NetworkX bipartite random graphs](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.bipartite.generators.random_graph.html) and [Sage/nauty](https://doc.sagemath.org/html/en/reference/graphs/sage/graphs/graph_generators.html) | Generate by probability or enumerate isomorphism classes | Uses terminal contacts, block margins and a target score to build a specific instance |
| [CGTea](https://github.com/rostam/CGTea) and [RLGT §4.3](https://arxiv.org/pdf/2602.17276#page=20) | Evaluate graph invariants or search for high scores | Supplies low positive targets, rare contributing edges and certified labels |
| [Earlier project papers II](https://ethduke.github.io/mostar-fixed-index/) and [IV](https://ethduke.github.io/mostar-unrestricted/) | Cyclic construction for larger fixed indices and unrestricted upper bound | Implements the later small-index station construction on both even order classes |

The comparisons concern documented capabilities. No benchmark against external specialist implementations or exhaustive priority search was performed. The compact format, grouped flow solver and certificate are coupled to this family. Keeping them in a separate library lets the ordinary mode use NetworkX while avoiding changes to its general graph interface.

## Mathematical contribution and software design

The preprint counts isomorphism classes of unmarked connected bipartite graphs. For even order n the leading term of the binary logarithm is n²/4 at zero and n²/8 at positive even sublinear indices from four onward. The new small-index construction supplies the matching lower rate at diameter eleven for 4, 6, 8, 10, 12 and 14. Earlier project work supplied the upper bound and the larger-index branch. The index-four example makes the small-index distinction concrete.

The proof counts many choices of dense matrices. To generate one finite example, we choose a highly structured fill. Seven incidence classes guarantee common neighbors. Integer flow assigns rectangular edge counts. Rotating surplus slots makes degrees exact. Two distance calculations, deleting and completing partially filled rectangles, bound all distances. A parity and degree check resolves the remaining differences. The [methods note](STATIONS.md) specifies which conditions the software checks. This restricted family need not attain the paper's entropy rate. It provides neither uniform sampling nor a finite test of the asymptotic count.

## Evaluation and research use

We evaluated all six target indices at n = 260,000 and 260,002 with seeds 0, 1 and 2. These orders test both residues modulo four and were chosen to leave enough room for channel padding. The fixed-order comparison below reports one representative per index at n = 260,000 and the median of six runs across both orders for that index.

| Target | Edges at 260,000 | Positive edges | Successful runs | Median seconds |
|---:|---:|---:|---:|---:|
| 4 | 4,167,801,551 | 2 | 6/6 | 2.078 |
| 6 | 4,166,493,071 | 3 | 6/6 | 2.045 |
| 8 | 4,168,315,468 | 4 | 6/6 | 1.995 |
| 10 | 4,165,728,806 | 5 | 6/6 | 1.957 |
| 12 | 4,169,022,123 | 6 | 6/6 | 2.021 |
| 14 | 4,165,157,493 | 7 | 6/6 | 1.997 |

The [generation script](../tools/benchmark_stations.py) timed construction and certification on macOS arm64, Python 3.12.1, NetworkX 3.5. All 36 outputs had diameter eleven. Median elapsed time was 2.018 s, range 1.940–2.727 s. With the decoded-core cache explicitly cleared before the first call for each index, the six cold calls had median 2.629 s. The other 30 had median 2.010 s. This distinction concerns the in-process cache only. Timings exclude Python startup, serialization, reloading and edge streaming. The 36 distinct record hashes do not establish pairwise nonisomorphism.

**Controlled comparison.** For the same index-four graph and identical 3,789-group certificate, [changing only the frontier union](../tools/compare_verifiers.py) reduced median verification time from 14.81 s to 1.70 s, an 8.71× ratio over three runs per method. Both returned identical group transmissions. The baseline iterates over set bits, while the optimized method caches neighborhood unions for subsets of eight vertices. This speedup applies to that implementation choice, independently of the enumeration theorem. [Raw timings](station-comparison.json)

**Representation.** The index-four JSON record occupies 190,975 bytes before compression and requires the packaged fixed cores and reader. A plain [graph6](https://users.cecs.anu.edu.au/~bdm/data/formats.txt) encoding would require 5,633,311,675 bytes before any optional header or newline, calculated from one bit per unordered pair and the order prefix. This is a format-size comparison. Graph6 was never materialized or timed.

**Cross-check.** At seed 0 and n = 260,000 a separate BFS traversed six sources per graph. All 36 source transmissions matched. Each case had a confirmed pair at distance eleven. For index four the pair was 8,822 and 138,068. [Distance histograms](station-bfs.json) · [Check code](../tools/check_stations.py)

## Limitations, disclosure and acknowledgements

These are internal single-machine measurements. The practical minimum order, sampling distribution, cross-platform reproducibility and external adoption remain unestablished. The evidence supports algorithm benchmarking in graph theory.

The work uses NetworkX for integral flows. AI systems contributed to the mathematical arguments, implementation, testing and writing. The underlying alphaXiv AI Track preprint has no external peer review. This note follows the organization of the [JOSS software-paper guidance](https://joss.readthedocs.io/en/latest/paper.html). It is not a journal submission or an artifact evaluation. References are linked next to the relevant claims. See [provenance and rights](../NOTICE.md).
