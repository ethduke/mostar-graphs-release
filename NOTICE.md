# Provenance and rights

© 2026 [ethduke](https://orcid.org/0009-0009-3990-3016)

* The [MIT License](LICENSE) covers the Python and C++ code, tests, build files, workflow and code examples.
* [CC BY 4.0](LICENSE-CC-BY-4.0.txt) covers the original documentation, text, figures, benchmark measurements and graph data. This includes `src/mostar_graphs/data/`, `examples/` and the data files in `docs/`.
* To reuse the data or documentation, credit ethduke, identify the version of [mostar-graphs](https://github.com/ethduke/mostar-graphs-release), link to [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and indicate changes. See the full licence for its terms.

The package metadata lists both licences because different files have different terms. The paper and external software retain their own terms. The benchmark uses [CGTea](https://github.com/rostam/CGTea/tree/c8e341d809a581fb2c34ff17d814af09c564fe61) and [Boost](https://www.boost.org/). Neither is bundled.

## Sources

* [Mostar index](https://doi.org/10.1007/s10910-018-0928-z), Došlić et al., introduced the invariant.
* The [project article](https://ethduke.github.io/mostar-entropy.html) provides the eight-vertex illustration and enumeration routine adapted in tools/eight.py. The included census runs it through order ten. Graph6 data are generated locally.
* [Paper II](https://ethduke.github.io/mostar-fixed-index/) and §4 of [the sublinear preprint](https://www.alphaxiv.org/abs/2612.bipartite-graphs-sublinear-mostar-index) supply the cyclic construction. Section 3 supplies the diameter-eleven station scheme, both large blocks, the six finite station cases and the original tools/cores.py constructor. The explicit Fano incidence fill, rotation format and distance checks are software design choices described in [the methods note](docs/STATIONS.md). The preprint is on the alphaXiv AI Track and has not been externally peer reviewed.
* The software, documentation, graphs and verification routines were developed with AI assistance. The implementation checks concrete outputs. Passing the tests does not certify the entire asymptotic argument or prove nonexistence outside the API.
