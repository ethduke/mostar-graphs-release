// Study control for known-simple, connected snapshots. Build CSR directly,
// then stop each search at the last discovery. Never store all-pairs distances.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

extern "C" std::int64_t control(unsigned n, std::size_t bytes, const unsigned char *p) try {
    if (!n || n > 10000 || !p || bytes % 4 || bytes > 2ULL*n*(n-1)) return -1;
    auto id = [p](std::size_t i) { return unsigned(p[i]) | (unsigned(p[i+1]) << 8); };
    std::vector<unsigned> offset(n+1), adj(bytes/2);
    for (std::size_t i = 0; i < bytes; i += 2) {
        const unsigned u = id(i);
        if (u >= n) return -1;
        ++offset[u+1];
    }
    for (unsigned u = 0; u < n; ++u) offset[u+1] += offset[u];
    auto pos = offset;
    for (std::size_t i = 0; i < bytes; i += 4) {
        const unsigned a = id(i), b = id(i+2);
        adj[pos[a]++] = b;
        adj[pos[b]++] = a;
    }
    std::vector<unsigned> q(n), depth(n);
    std::vector<std::int64_t> sums(n);
    unsigned diameter = 0;
    for (unsigned source = 0; source < n; ++source) {
        std::fill(depth.begin(), depth.end(), n);
        depth[source] = 0;
        q[0] = source;
        unsigned count = 1;
        std::int64_t sum = 0;
        for (unsigned i = 0; i < count && count < n; ++i) {
            unsigned v = q[i];
            for (unsigned j = offset[v]; j < offset[v+1]; ++j) {
                unsigned w = adj[j];
                if (depth[w] == n) {
                    q[count++] = w;
                    depth[w] = depth[v] + 1;
                    sum += depth[w];
                }
            }
        }
        if (count != n) return -1;
        diameter = std::max(diameter, depth[q[n-1]]);
        sums[source] = sum;
    }
    std::int64_t result = 0;
    for (std::size_t i = 0; i < bytes; i += 4) {
        auto d = sums[id(i)] - sums[id(i+2)];
        result += d < 0 ? -d : d;
    }
    return (result << 16) | diameter;
} catch (...) {
    return -1;
}
