#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

namespace {

[[noreturn]] void finish(double pts) {
    if (!std::isfinite(pts) || pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    if (pts == 0.0) {
        std::puts("POINTS 0");
    } else if (pts == 100.0) {
        std::puts("POINTS 100");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

class FastReader {
public:
    explicit FastReader(const char* path, size_t max_bytes = 0)
        : max_bytes_(max_bytes) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastReader() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    int next_char() {
        if (pos_ >= len_) {
            if (!fp_ || limit_exceeded_) return EOF;
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
            total_bytes_ += len_;
            if (max_bytes_ > 0 && total_bytes_ > max_bytes_) {
                limit_exceeded_ = true;
                return EOF;
            }
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }

    bool read_ll(long long& out) {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        if (c == EOF) return false;

        bool neg = false;
        if (c == '-') {
            neg = true;
            c = next_char();
            if (c == EOF || c < '0' || c > '9') return false;
        }
        if (c < '0' || c > '9') return false;

        unsigned long long val = 0;
        const unsigned long long lim =
            neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
                : static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        int digits = 0;
        while (c != EOF && !is_ws(c)) {
            if (c < '0' || c > '9') return false;
            int d = c - '0';
            if (val > (lim - static_cast<unsigned long long>(d)) / 10ULL) return false;
            val = val * 10ULL + static_cast<unsigned long long>(d);
            if (++digits > 32) return false;
            c = next_char();
        }
        if (limit_exceeded_) return false;
        if (neg) {
            if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
                out = std::numeric_limits<long long>::min();
            } else {
                out = -static_cast<long long>(val);
            }
        } else {
            out = static_cast<long long>(val);
        }
        return true;
    }

    bool has_more_tokens() {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        return c != EOF || limit_exceeded_;
    }

private:
    FILE* fp_ = nullptr;
    char buf_[1 << 16];
    size_t pos_ = 0;
    size_t len_ = 0;
    size_t total_bytes_ = 0;
    size_t max_bytes_ = 0;
    bool limit_exceeded_ = false;
};

struct DSU {
    std::vector<int> p;
    explicit DSU(int n) : p(n + 1, -1) {}
    int find(int x) {
        int r = x;
        while (p[r] >= 0) r = p[r];
        while (p[x] >= 0) {
            int nx = p[x];
            p[x] = r;
            x = nx;
        }
        return r;
    }
    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) return false;
        if (p[a] > p[b]) std::swap(a, b);
        p[a] += p[b];
        p[b] = a;
        return true;
    }
};

static inline uint64_t pack_edge(int u, int v) {
    if (u > v) std::swap(u, v);
    return (static_cast<uint64_t>(u) << 32) | static_cast<uint64_t>(v);
}

static inline uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastReader in(argv[1]);
    if (!in.ok()) finish(0.0);

    // K <= 400,000 -> ~800,000 lines (~20MB max typical). Cap at 128MB.
    FastReader out(argv[2], 128ULL << 20);
    if (!out.ok()) finish(0.0);

    long long N_ll = 0;
    if (!in.read_ll(N_ll) || N_ll < 4 || N_ll > 100000) finish(0.0);
    int N = static_cast<int>(N_ll);

    std::vector<int> deg(N + 1, 0);
    std::vector<uint64_t> req_edges;
    req_edges.reserve(2 * N);

    for (int i = 1; i <= N - 1; ++i) {
        long long pi = 0;
        if (!in.read_ll(pi) || pi < 1 || pi > i) finish(0.0);
        int u = static_cast<int>(pi);
        int v = i + 1;
        ++deg[u];
        ++deg[v];
        req_edges.push_back(pack_edge(u, v));
    }

    // Outer ring road connects leaves in increasing order of vertex label.
    std::vector<int> leaves;
    leaves.reserve(N);
    for (int u = 1; u <= N; ++u) {
        if (deg[u] == 1) leaves.push_back(u);
    }
    int k_leaves = static_cast<int>(leaves.size());
    if (k_leaves >= 2) {
        for (int i = 0; i < k_leaves; ++i) {
            int u = leaves[i];
            int v = leaves[(i + 1) % k_leaves];
            req_edges.push_back(pack_edge(u, v));
        }
    }

    std::sort(req_edges.begin(), req_edges.end());
    req_edges.erase(std::unique(req_edges.begin(), req_edges.end()), req_edges.end());

    // Read contestant output.
    long long K_ll = 0;
    if (!out.read_ll(K_ll) || K_ll < 1 || K_ll > 4LL * N) finish(0.0);
    int K = static_cast<int>(K_ll);

    struct Bag {
        uint8_t sz;
        int v[4];
    };
    std::vector<Bag> bags(K + 1);
    std::vector<int> v_cnt(N + 1, 0);

    for (int i = 1; i <= K; ++i) {
        long long sz_ll = 0;
        if (!out.read_ll(sz_ll) || sz_ll < 0 || sz_ll > 4) finish(0.0);
        int sz = static_cast<int>(sz_ll);
        bags[i].sz = static_cast<uint8_t>(sz);
        for (int t = 0; t < sz; ++t) {
            long long x_ll = 0;
            if (!out.read_ll(x_ll) || x_ll < 1 || x_ll > N) finish(0.0);
            int x = static_cast<int>(x_ll);
            for (int prev = 0; prev < t; ++prev) {
                if (bags[i].v[prev] == x) finish(0.0);  // Duplicate element in set X_i.
            }
            bags[i].v[t] = x;
            ++v_cnt[x];
        }
    }

    // Check every original vertex appears in at least one bag.
    for (int j = 1; j <= N; ++j) {
        if (v_cnt[j] == 0) finish(0.0);
    }

    // Read K - 1 tree edges, check tree structure and running intersection (revolutionary set).
    DSU dsu(K);
    std::vector<int> e_cnt(N + 1, 0);
    for (int i = 0; i < K - 1; ++i) {
        long long a_ll = 0, b_ll = 0;
        if (!out.read_ll(a_ll) || !out.read_ll(b_ll)) finish(0.0);
        if (a_ll < 1 || a_ll > K || b_ll < 1 || b_ll > K || a_ll == b_ll) finish(0.0);
        int a = static_cast<int>(a_ll);
        int b = static_cast<int>(b_ll);
        if (!dsu.unite(a, b)) finish(0.0);  // Cycle -> not a tree.

        const Bag& ba = bags[a];
        const Bag& bb = bags[b];
        for (int p = 0; p < ba.sz; ++p) {
            int u = ba.v[p];
            for (int q = 0; q < bb.sz; ++q) {
                if (u == bb.v[q]) {
                    ++e_cnt[u];
                    break;
                }
            }
        }
    }

    if (out.has_more_tokens()) finish(0.0);

    // For a tree T, induced subgraph T[S_j] is connected iff |E(T[S_j])| == |S_j| - 1.
    for (int j = 1; j <= N; ++j) {
        if (e_cnt[j] != v_cnt[j] - 1) finish(0.0);
    }

    // Check every required road (tree + outer ring) is contained in at least one bag.
    size_t E = req_edges.size();
    size_t cap = 1;
    while (cap < E * 2 + 16) cap <<= 1;
    size_t mask = cap - 1;
    std::vector<uint64_t> ht_key(cap, 0);
    std::vector<int> ht_idx(cap, -1);
    for (size_t i = 0; i < E; ++i) {
        uint64_t key = req_edges[i];
        size_t pos = static_cast<size_t>(splitmix64(key)) & mask;
        while (ht_idx[pos] != -1) pos = (pos + 1) & mask;
        ht_key[pos] = key;
        ht_idx[pos] = static_cast<int>(i);
    }

    std::vector<uint8_t> covered(E, 0);
    size_t cov_cnt = 0;
    for (int i = 1; i <= K; ++i) {
        const Bag& b = bags[i];
        for (int p = 0; p < b.sz; ++p) {
            for (int q = p + 1; q < b.sz; ++q) {
                uint64_t key = pack_edge(b.v[p], b.v[q]);
                size_t pos = static_cast<size_t>(splitmix64(key)) & mask;
                while (ht_idx[pos] != -1) {
                    if (ht_key[pos] == key) {
                        int idx = ht_idx[pos];
                        if (!covered[idx]) {
                            covered[idx] = 1;
                            ++cov_cnt;
                        }
                        break;
                    }
                    pos = (pos + 1) & mask;
                }
            }
        }
    }

    if (cov_cnt != E) finish(0.0);

    // Scoring: x = K, a = 3*N.
    if (K == 0) finish(100.0);
    long long a_int = 3LL * N;
    if (K >= a_int) {
        double L_val = 60.0 * std::max(0.0, static_cast<double>(5LL * N - K) / static_cast<double>(2LL * N));
        finish(L_val);
    } else {
        double P = std::min(100.0, 60.0 + std::log(static_cast<double>(a_int) / static_cast<double>(K)));
        finish(P);
    }
}
