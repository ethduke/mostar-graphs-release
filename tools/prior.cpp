// All scratch storage belongs to one call. The input is an immutable stream
// of little-endian uint16 endpoint pairs. No labels, hints or scores are read.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <new>
#include <vector>

namespace {
using Id = std::uint16_t;
using U = std::uint32_t;
using Word = std::uint64_t;
using std::size_t;
enum Route : U { Tree = 1, Formula = 2, BFS = 3 };

U endpoint(const unsigned char* b) {
    return U(b[0]) | (U(b[1]) << 8);
}

struct Graph {
    U n;
    std::vector<U> offset;
    std::vector<Id> adj;

    explicit Graph(U n) : n(n), offset(n + 1) {}

    bool build(const unsigned char* data, size_t length) {
        for (size_t i = 0; i < length; i += 4) {
            U u = endpoint(data+i), v = endpoint(data+i+2);
            if (u >= n || v >= n || u == v) return false;
            ++offset[u+1];
            ++offset[v+1];
        }
        for (U i = 0; i < n; ++i) offset[i+1] += offset[i];
        auto next = offset;
        adj.resize(length/2);
        for (size_t i = 0; i < length; i += 4) {
            U u = endpoint(data+i), v = endpoint(data+i+2);
            adj[next[u]++] = Id(v);
            adj[next[v]++] = Id(u);
        }
        return true;
    }
    U degree(U u) const { return offset[u+1]-offset[u]; }
};

std::int64_t result(Word score, U diameter) {
    return static_cast<std::int64_t>((score << 16) | diameter);
}

// With n-1 undirected edges, reaching every vertex proves this is a tree,
// even if a malformed input stream could have contained a repeated edge.
std::int64_t tree(const Graph& g) {
    const U n = g.n;
    std::vector<U> parent(n, n), order(n);
    parent[0] = order[0] = 0;
    U end = 1;
    for (U i = 0; i < end; ++i) {
        U u = order[i];
        for (U j = g.offset[u]; j < g.offset[u+1]; ++j) {
            U v = g.adj[j];
            if (parent[v] == n) {
                parent[v] = u;
                order[end++] = v;
            }
        }
    }
    if (end != n) return -1;
    std::vector<U> size(n, 1), height(n);
    U diameter = 0;
    Word score = 0;
    while (--end) {
        U u = order[end], p = parent[u], s = size[u];
        score += 2*s > n ? 2*s - n : n - 2*s;
        size[p] += s;
        // Join this branch to the longest previously processed sibling.
        diameter = std::max(diameter, height[p] + height[u] + 1);
        height[p] = std::max(height[p], height[u] + 1);
    }
    return result(score, diameter);
}

// Return the eccentricity of vertex zero, or zero on malformed input.
// Reuse this BFS as the first source if the short-distance test fails.
U inspect(const Graph& g, std::vector<U>& depth, std::vector<U>& q,
          bool& bipartite, U& total) {
    std::vector<U> mark(g.n, g.n);
    depth[0] = q[0] = 0;
    U end = 1;
    for (U i = 0; i < end; ++i) {
        U u = q[i];
        for (U j = g.offset[u]; j < g.offset[u+1]; ++j) {
            U v = g.adj[j];
            if (mark[v] == u) return 0;
            mark[v] = u;
            if (depth[v] == g.n) {
                depth[v] = depth[u] + 1;
                total += depth[v];
                q[end++] = v;
            } else if (depth[u] == depth[v]) {
                bipartite = false;
            }
        }
    }
    return end == g.n ? depth[q[end-1]] : 0;
}

// Pack only the target side. Union rows of neighbors for distance two.
// One direction suffices to certify every opposite-side pair by symmetry.
bool side_sums(const Graph& g, const std::vector<U>& side,
               const std::vector<U>& other, const std::vector<U>& local,
               bool certify, std::vector<U>& sums, U& diameter) {
    const U a = U(side.size()), b = U(other.size());
    const size_t width = (a+63)/64;
    std::vector<Word> one(b*width), two(a*width);
    auto unite = [width](Word* dst, const Word* src) {
        for (size_t i = 0; i < width; ++i) dst[i] |= src[i];
    };
    for (U v : other) {
        Word* row = one.data() + local[v]*width;
        for (U j = g.offset[v]; j < g.offset[v+1]; ++j) {
            U k = local[g.adj[j]];
            row[k/64] |= Word(1) << (k%64);
        }
    }
    for (U u : side) {
        Word* row = two.data() + local[u]*width;
        for (U j = g.offset[u]; j < g.offset[u+1]; ++j) {
            U v = g.adj[j];
            unite(row, one.data() + local[v]*width);
            if (g.degree(v) == a) break;
        }
        U miss = a;
        for (size_t j = 0; j < width; ++j) miss -= __builtin_popcountll(row[j]);
        sums[u] = 2*(a-1) + 3*b + 2*miss - 2*g.degree(u);
        diameter = std::max(diameter, miss ? 4u : g.degree(u)<b ? 3u : a>1 ? 2u : 1u);
    }
    if (certify) {
        std::vector<Word> target(width, ~Word(0)), covered(width);
        if (a%64) target.back() = (Word(1) << (a%64))-1;
        for (U v : other) {
            std::fill(covered.begin(), covered.end(), 0);
            bool full = false;
            for (U j = g.offset[v]; j < g.offset[v+1]; ++j) {
                unite(covered.data(), two.data() + local[g.adj[j]]*width);
                if (covered == target) {
                    full = true;
                    break;
                }
            }
            if (!full) return false;
        }
    }
    return true;
}

U formula(const Graph& g, const std::vector<U>& depth, std::vector<U>& sums) {
    std::vector<U> sides[2], local(g.n);
    for (U u = 0; u < g.n; ++u) {
        auto& side = sides[depth[u]%2];
        local[u] = U(side.size());
        side.push_back(u);
    }
    if (sides[0].size() > sides[1].size()) sides[0].swap(sides[1]);
    U diameter = 1;
    if (!side_sums(g, sides[0], sides[1], local, true, sums, diameter)) return 0;
    side_sums(g, sides[1], sides[0], local, false, sums, diameter);
    return diameter;
}

// Discovery order is by layer. Count the new layer in bulk and stop as
// soon as the last vertex is discovered. The first BFS proved connectivity.
U direct(const Graph& g, std::vector<U>& sums, std::vector<U>& q, U diameter) {
    std::vector<U> seen(g.n);
    for (U root = 1; root < g.n; ++root) {
        q[0] = root;
        seen[root] = root;
        U i = 0, end = 1, depth = 0, total = 0;
        while (end < g.n) {
            U stop = end;
            while (i < stop && end < g.n) {
                U u = q[i++];
                for (U j = g.offset[u]; j < g.offset[u+1]; ++j) {
                    U v = g.adj[j];
                    if (seen[v] != root) {
                        seen[v] = root;
                        q[end++] = v;
                    }
                }
            }
            total += (++depth) * (end-stop);
        }
        diameter = std::max(diameter, depth);
        sums[root] = total;
    }
    return diameter;
}

std::int64_t score(U n, size_t length, const unsigned char* data, U* route) try {
    if (n < 2 || n > 10000 || !data || length%4 || length/4 < n-1 || length/4 > n*(n-1)/2)
        return -1;
    Graph g(n);
    if (!g.build(data, length)) return -1;
    if (length/4 == n-1) {
        if (route) *route = Tree;
        return tree(g);
    }
    std::vector<U> depth(n, n), q(n), sums(n);
    U root_sum = 0;
    bool bipartite = true;
    U ecc = inspect(g, depth, q, bipartite, root_sum);
    if (!ecc) return -1;
    U diameter = bipartite && ecc <= 4 ? formula(g, depth, sums) : 0;
    if (!diameter) {
        if (route) *route = BFS;
        sums[0] = root_sum;  // discard any partial formula result
        diameter = direct(g, sums, q, ecc);
    } else if (route) {
        *route = Formula;
    }
    Word value = 0;
    for (size_t i = 0; i < length; i += 4) {
        U a = sums[endpoint(data+i)], b = sums[endpoint(data+i+2)];
        value += a > b ? a-b : b-a;
    }
    return result(value, diameter);
} catch (const std::bad_alloc&) {
    return -2;
} catch (...) {
    return -1;
}
} // namespace

extern "C" std::int64_t mostar_score(U n, size_t length, const unsigned char* data) {
    return score(n, length, data, nullptr);
}

extern "C" std::int64_t mostar_score_route(U n, size_t length, const unsigned char* data, U* route) {
    return score(n, length, data, route);
}
