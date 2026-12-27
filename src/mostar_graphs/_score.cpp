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
enum Route : U { Tree = 1, Formula = 2, BFS = 3, Interval = 4, Biclique = 5, Clique = 6 };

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
    std::vector<U> scratch(4*n);
    U *parent = scratch.data(), *order = parent+n, *size = order+n, *height = size+n;
    std::fill_n(parent, n, n);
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
    std::fill_n(size, n, 1);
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
    // One universal neighbor joins every pair on this side in two steps.
    // Every opposite vertex has a neighbor here, so coverage also follows.
    if (std::any_of(other.begin(), other.end(), [&](U v) { return g.degree(v) == a; })) {
        for (U u : side) {
            sums[u] = 2*(a-1) + 3*b - 2*g.degree(u);
            diameter = std::max(diameter, g.degree(u)<b ? 3u : a>1 ? 2u : 1u);
        }
        return true;
    }
    const size_t width = (a+63)/64;
    std::vector<Word> one(b*width), two(certify ? a*width : width);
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
        Word* row = two.data();
        if (certify) row += local[u]*width;
        else std::fill_n(row, width, Word(0));
        for (U j = g.offset[u]; j < g.offset[u+1]; ++j) {
            U v = g.adj[j];
            unite(row, one.data() + local[v]*width);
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
    const U a = U(sides[1].size()), b = U(sides[0].size());
    if (b <= 8) {
        // Distance bound established above. A large-side vertex's missing
        // peers have neighborhoods contained in the complement of its mask.
        U freq[256] = {};
        std::vector<unsigned char> masks(a);
        for (U u : sides[1]) {
            U mask = 0;
            for (U j = g.offset[u]; j < g.offset[u+1]; ++j)
                mask |= U(1) << local[g.adj[j]];
            masks[local[u]] = static_cast<unsigned char>(mask);
            ++freq[mask];
        }
        U limit = U(1)<<b;
        for (U bit = 1; bit < limit; bit *= 2)
            for (U mask = 0; mask < limit; ++mask)
                if (mask & bit) freq[mask] += freq[mask^bit];
        for (U u : sides[1]) {
            U miss = freq[(limit-1)^masks[local[u]]];
            sums[u] = 2*(a-1) + 3*b + 2*miss - 2*g.degree(u);
            diameter = std::max(diameter, miss ? 4u : g.degree(u)<b ? 3u : 2u);
        }
    } else {
        side_sums(g, sides[1], sides[0], local, false, sums, diameter);
    }
    return diameter;
}

// Once connectivity is known, expand moderate-width frontiers a row at a
// time. The largest matrix here is 128 KiB. Long paths retain queue BFS.
template <U W>
U packed_bfs(const Graph& g, std::vector<U>& sums, U diameter) {
    std::vector<Word> rows(g.n*W);
    for (U u = 0; u < g.n; ++u) {
        for (U j = g.offset[u]; j < g.offset[u+1]; ++j) {
            U v = g.adj[j];
            rows[u*W + v/64] |= Word(1) << (v%64);
        }
    }
    for (U root = 1; root < g.n; ++root) {
        Word seen[W], layer[W];
        std::copy_n(rows.data()+root*W, W, layer);
        std::copy_n(layer, W, seen);
        seen[root/64] |= Word(1) << (root%64);
        U total = g.degree(root), reached = total+1, depth = 1;
        while (reached < g.n) {
            Word next[W] = {};
            for (U i = 0; i < W; ++i) {
                for (Word x = layer[i]; x; x &= x-1) {
                    const Word* row = rows.data() + W*(64*i+__builtin_ctzll(x));
                    for (U j = 0; j < W; ++j) next[j] |= row[j];
                }
            }
            U count = 0;
            for (U j = 0; j < W; ++j) {
                layer[j] = next[j] & ~seen[j];
                seen[j] |= layer[j];
                count += __builtin_popcountll(layer[j]);
            }
            total += (++depth)*count;
            reached += count;
        }
        sums[root] = total;
        diameter = std::max(diameter, depth);
    }
    return diameter;
}

// Discovery order is by layer. Count the new layer in bulk and stop as
// soon as the last vertex is discovered. The first BFS proved connectivity.
U direct(const Graph& g, std::vector<U>& sums, std::vector<U>& q, U diameter) {
    if (diameter <= 16) {
        if (g.n <= 128) return packed_bfs<2>(g, sums, diameter);
        if (g.n <= 256) return packed_bfs<4>(g, sums, diameter);
        if (g.n <= 512) return packed_bfs<8>(g, sums, diameter);
        if (g.n <= 1024) return packed_bfs<16>(g, sums, diameter);
    }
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

// Recognize equal sides A_i, B_j in packed order, with all edges satisfying
// 0 <= (j-i mod s) < d. There are exactly s*d permissible pairs. Checking
// membership and uniqueness therefore proves equality, even for shuffled
// edges. A miss leaves the general validator and exact scorer in charge.
std::int64_t interval(U s, U d, size_t length, const unsigned char* data) {
    std::vector<Word> seen((s*d+63)/64);
    for (size_t i = 0; i < length; i += 4) {
        U u = endpoint(data+i), v = endpoint(data+i+2);
        if (u > v) std::swap(u, v);
        if (u >= s || v < s || v >= 2*s) return 0;
        U delta = v-u;
        if (delta >= s) delta -= s;
        if (delta >= d) return 0;
        U id = u*d + delta;
        Word mask = Word(1) << (id%64);
        if (seen[id/64] & mask) return 0;
        seen[id/64] |= mask;
    }
    // Simultaneous rotation and A_i <-> B_{-i} act transitively, so
    // transmissions agree. From A_0, after 2k and 2k+1 steps the reachable
    // intervals have lengths 1+2k(d-1) and d+2k(d-1), capped at s.
    U step = 2*(d-1);
    U even = 2*((s-1+step-1)/step);
    U odd = 1+2*((s-d+step-1)/step);
    return result(0, std::max(even, odd));
}

// For at most 64 vertices each entire BFS frontier fits in one word.
// This branch receives only non-trees, and validates the packed data itself.
std::int64_t small(U n, size_t length, const unsigned char* data, U* route) {
    Word adj[64] = {};
    U sums[64];
    for (size_t i = 0; i < length; i += 4) {
        U u = endpoint(data+i), v = endpoint(data+i+2);
        if (u >= n || v >= n || u == v || (adj[u] & (Word(1)<<v))) return -1;
        adj[u] |= Word(1)<<v;
        adj[v] |= Word(1)<<u;
    }
    const Word all = ~Word(0) >> (64-n);
    const Word side = adj[0];
    U a = __builtin_popcountll(side), b = n-a;
    if (length/4 == a*b) {
        U i = 0;
        while (i < n && adj[i] == ((side >> i & 1) ? all^side : side)) ++i;
        if (i == n) {
            if (route) *route = Biclique;
            return result(Word(a)*b*(a > b ? a-b : b-a), 2);
        }
    }
    U diameter = 0;
    for (U u = 0; u < n; ++u) {
        Word layer = adj[u], seen = layer | (Word(1)<<u);
        U depth = 1, total = __builtin_popcountll(layer);
        while (seen != all) {
            Word next = 0;
            for (; layer; layer &= layer-1) next |= adj[__builtin_ctzll(layer)];
            layer = next & ~seen;
            if (!layer) return -1;
            seen |= layer;
            total += (++depth) * __builtin_popcountll(layer);
        }
        sums[u] = total;
        diameter = std::max(diameter, depth);
    }
    Word value = 0;
    for (size_t i = 0; i < length; i += 4) {
        U x = sums[endpoint(data+i)], y = sums[endpoint(data+i+2)];
        value += x > y ? x-y : y-x;
    }
    if (route) *route = BFS;
    return result(value, diameter);
}

// At the extremal edge count, uniqueness proves every pair is present.
// Triangular indexing stores one bit per possible unordered pair.
std::int64_t clique(U n, size_t length, const unsigned char* data) {
    std::vector<Word> seen((length/4+63)/64);
    for (size_t i = 0; i < length; i += 4) {
        U u = endpoint(data+i), v = endpoint(data+i+2);
        if (u > v) std::swap(u, v);
        if (u == v || v >= n) return -1;
        U id = v*(v-1)/2 + u;
        Word mask = Word(1) << (id%64);
        if (seen[id/64] & mask) return -1;
        seen[id/64] |= mask;
    }
    return result(0, 1);
}

std::int64_t score(U n, size_t length, const unsigned char* data, U* route) try {
    if (n < 2 || n > 10000 || !data || length%4 || length/4 < n-1 || length/4 > n*(n-1)/2)
        return -1;
    U m = U(length/4), s = n/2;
    if (n > 2 && m == n*(n-1)/2) {
        if (route) *route = Clique;
        return clique(n, length, data);
    }
    if (n%2 == 0 && m >= n && m <= s*s && m%s == 0 &&
            (endpoint(data) < s) != (endpoint(data+2) < s)) {
        if (auto answer = interval(s, m/s, length, data)) {
            if (route) *route = m == s*s ? Biclique : Interval;
            return answer;
        }
    }
    if (n <= 64 && m >= n) return small(n, length, data, route);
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
    // A connected simple bipartite graph with a*b edges is K_{a,b}.
    // Non-tree bicliques have eccentricity two at every vertex.
    if (bipartite && ecc == 2) {
        U a = g.degree(0), b = n-a;
        if (m == a*b) {
            if (route) *route = Biclique;
            return result(Word(m)*(a > b ? a-b : b-a), 2);
        }
    }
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
