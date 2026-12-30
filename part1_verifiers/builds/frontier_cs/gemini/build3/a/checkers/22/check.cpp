#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <numeric>
#include <vector>

namespace {

void finish(double pts) {
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

class FastScanner {
public:
    explicit FastScanner(const char* path) {
        fp_ = std::fopen(path, "rb");
    }
    ~FastScanner() {
        if (fp_) std::fclose(fp_);
    }
    bool ok() const { return fp_ != nullptr; }

    bool read_ll(long long& out) {
        int c = skip_ws();
        if (c == EOF) return false;
        bool neg = false;
        if (c == '-') {
            neg = true;
            c = next_char();
        }
        if (c < '0' || c > '9') return false;
        unsigned long long val = 0;
        int digits = 0;
        constexpr unsigned long long kMaxPos = static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        constexpr unsigned long long kMaxNeg = kMaxPos + 1ULL;
        const unsigned long long lim = neg ? kMaxNeg : kMaxPos;
        while (c >= '0' && c <= '9') {
            if (++digits > 32) return false;
            unsigned long long d = static_cast<unsigned long long>(c - '0');
            if (val > (lim - d) / 10ULL) return false;
            val = val * 10ULL + d;
            c = next_char();
        }
        if (c != EOF && !is_ws(c)) return false;
        if (neg) {
            if (val == kMaxNeg) out = std::numeric_limits<long long>::min();
            else out = -static_cast<long long>(val);
        } else {
            out = static_cast<long long>(val);
        }
        return true;
    }

    bool expect_eof() {
        int c = skip_ws();
        return c == EOF;
    }

private:
    static bool is_ws(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
    int next_char() {
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }
    int skip_ws() {
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        return c;
    }

    FILE* fp_ = nullptr;
    char buf_[65536];
    size_t pos_ = 0;
    size_t len_ = 0;
};

struct EdgeHashTable {
    static constexpr uint64_t kEmpty = 0;
    std::vector<uint64_t> keys;
    std::vector<uint8_t> covered;
    size_t mask = 0;
    size_t num_edges = 0;

    explicit EdgeHashTable(size_t expected) {
        size_t cap = 1;
        while (cap < expected * 3) cap <<= 1;
        keys.assign(cap, kEmpty);
        covered.assign(cap, 0);
        mask = cap - 1;
    }

    static inline uint64_t mix(uint64_t x) {
        x += 0x9e3779b97f4a7c15ULL;
        x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
        x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
        return x ^ (x >> 31);
    }

    static inline uint64_t pack(int u, int v) {
        if (u > v) std::swap(u, v);
        return (static_cast<uint64_t>(u) << 32) | static_cast<uint64_t>(v);
    }

    void insert(int u, int v) {
        if (u == v) return;
        uint64_t key = pack(u, v);
        size_t slot = static_cast<size_t>(mix(key)) & mask;
        while (keys[slot] != kEmpty) {
            if (keys[slot] == key) return;
            slot = (slot + 1) & mask;
        }
        keys[slot] = key;
        num_edges++;
    }

    void mark_covered(int u, int v) {
        uint64_t key = pack(u, v);
        size_t slot = static_cast<size_t>(mix(key)) & mask;
        while (keys[slot] != kEmpty) {
            if (keys[slot] == key) {
                covered[slot] = 1;
                return;
            }
            slot = (slot + 1) & mask;
        }
    }

    bool all_covered() const {
        size_t cnt = 0;
        for (size_t i = 0; i < keys.size(); ++i) {
            if (keys[i] != kEmpty) {
                if (!covered[i]) return false;
                cnt++;
            }
        }
        return cnt == num_edges;
    }
};

struct DSU {
    std::vector<int> p, r;
    explicit DSU(int n) : p(n + 1), r(n + 1, 0) {
        std::iota(p.begin(), p.end(), 0);
    }
    int find(int x) {
        while (p[x] != x) {
            p[x] = p[p[x]];
            x = p[x];
        }
        return x;
    }
    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) return false;
        if (r[a] < r[b]) std::swap(a, b);
        p[b] = a;
        if (r[a] == r[b]) r[a]++;
        return true;
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastScanner fin(argv[1]);
    FastScanner fout(argv[2]);
    if (!fin.ok() || !fout.ok()) finish(0.0);

    long long N_ll = 0;
    if (!fin.read_ll(N_ll) || N_ll < 4 || N_ll > 100000) finish(0.0);
    const int N = static_cast<int>(N_ll);

    std::vector<int> deg(N + 1, 0);
    EdgeHashTable req_edges(static_cast<size_t>(2 * N + 16));

    for (int i = 1; i <= N - 1; ++i) {
        long long p_ll = 0;
        if (!fin.read_ll(p_ll) || p_ll < 1 || p_ll > i) finish(0.0);
        int p = static_cast<int>(p_ll);
        int v = i + 1;
        deg[p]++;
        deg[v]++;
        req_edges.insert(p, v);
    }

    // Outer ring roads connect all intersections with degree 1 in increasing order of label.
    std::vector<int> leaves;
    leaves.reserve(N);
    for (int i = 1; i <= N; ++i) {
        if (deg[i] == 1) leaves.push_back(i);
    }
    const int k = static_cast<int>(leaves.size());
    if (k >= 2) {
        for (int i = 0; i < k; ++i) {
            req_edges.insert(leaves[i], leaves[(i + 1) % k]);
        }
    }

    // Parse contestant output.
    long long K_ll = 0;
    if (!fout.read_ll(K_ll) || K_ll < 1 || K_ll > 4LL * N) finish(0.0);
    const int K = static_cast<int>(K_ll);

    std::vector<std::array<int, 4>> bags(K + 1);
    std::vector<uint8_t> bag_sz(K + 1, 0);
    std::vector<int> cnt_v(N + 1, 0);
    std::vector<int> cnt_e(N + 1, 0);

    for (int i = 1; i <= K; ++i) {
        long long sz_ll = 0;
        if (!fout.read_ll(sz_ll) || sz_ll < 0 || sz_ll > 4) finish(0.0);
        int sz = static_cast<int>(sz_ll);
        bag_sz[i] = static_cast<uint8_t>(sz);
        for (int j = 0; j < sz; ++j) {
            long long x_ll = 0;
            if (!fout.read_ll(x_ll) || x_ll < 1 || x_ll > N) finish(0.0);
            int x = static_cast<int>(x_ll);
            for (int t = 0; t < j; ++t) {
                if (bags[i][t] == x) finish(0.0);  // duplicate element in set X_i
            }
            bags[i][j] = x;
            cnt_v[x]++;
        }
        for (int a = 0; a < sz; ++a) {
            for (int b = a + 1; b < sz; ++b) {
                req_edges.mark_covered(bags[i][a], bags[i][b]);
            }
        }
    }

    DSU dsu(K);
    for (int i = 0; i < K - 1; ++i) {
        long long a_ll = 0, b_ll = 0;
        if (!fout.read_ll(a_ll) || !fout.read_ll(b_ll)) finish(0.0);
        if (a_ll < 1 || a_ll > K || b_ll < 1 || b_ll > K) finish(0.0);
        int a = static_cast<int>(a_ll);
        int b = static_cast<int>(b_ll);
        if (!dsu.unite(a, b)) finish(0.0);  // cycle or self-loop -> not a tree

        int sa = bag_sz[a];
        int sb = bag_sz[b];
        for (int ia = 0; ia < sa; ++ia) {
            int va = bags[a][ia];
            for (int ib = 0; ib < sb; ++ib) {
                if (va == bags[b][ib]) {
                    cnt_e[va]++;
                }
            }
        }
    }

    if (!fout.expect_eof()) finish(0.0);

    // Check all original roads (tree + outer ring) are covered by some bag.
    if (!req_edges.all_covered()) finish(0.0);

    // Check every j in 1..N appears in a non-empty connected subtree (revolutionary set).
    for (int j = 1; j <= N; ++j) {
        if (cnt_v[j] < 1 || cnt_e[j] != cnt_v[j] - 1) finish(0.0);
    }

    // Scoring: a = 3*N; L(x) = 60 * max(0, (5*N - x) / (2*N)); upper branch 60 + ln(a / x).
    const long long a = 3LL * N;
    if (K >= a) {
        double pts = 60.0 * std::max(0.0, static_cast<double>(5LL * N - K) / static_cast<double>(2LL * N));
        finish(pts);
    } else {
        double ratio = static_cast<double>(a) / static_cast<double>(K);
        double pts = std::min(100.0, 60.0 + std::log(ratio));
        finish(pts);
    }
}
