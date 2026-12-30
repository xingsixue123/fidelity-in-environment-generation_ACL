#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <numeric>
#include <vector>

namespace {

void fail() {
    std::printf("POINTS 0\n");
    std::exit(0);
}

void finish(double pts) {
    if (!std::isfinite(pts)) pts = 0.0;
    if (pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    std::printf("POINTS %.10f\n", pts);
    std::exit(0);
}

class SafeReader {
    std::FILE* fp_;
    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf_[BUF_SZ];
    size_t pos_ = 0, len_ = 0;

    int next_byte() {
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, BUF_SZ, fp_);
            pos_ = 0;
            if (len_ == 0) return -1;
        }
        return buf_[pos_++];
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }

public:
    explicit SafeReader(std::FILE* fp) : fp_(fp) {}

    bool read_ll(long long& out, long long lo, long long hi) {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        if (c == -1) return false;

        char tok[32];
        int tlen = 0;
        while (c != -1 && !is_ws(c)) {
            if (c == 0 || tlen >= 30) return false;
            tok[tlen++] = static_cast<char>(c);
            c = next_byte();
        }
        tok[tlen] = '\0';

        int i = 0;
        bool neg = false;
        if (tok[0] == '-') {
            neg = true;
            i = 1;
        }
        if (i >= tlen) return false;

        unsigned long long val = 0;
        const unsigned long long limit =
            neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
                : static_cast<unsigned long long>(std::numeric_limits<long long>::max());

        for (; i < tlen; ++i) {
            if (tok[i] < '0' || tok[i] > '9') return false;
            unsigned long long d = static_cast<unsigned long long>(tok[i] - '0');
            if (val > (limit - d) / 10ULL) return false;
            val = val * 10ULL + d;
        }

        long long sval;
        if (neg) {
            if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
                sval = std::numeric_limits<long long>::min();
            } else {
                sval = -static_cast<long long>(val);
            }
        } else {
            sval = static_cast<long long>(val);
        }

        if (sval < lo || sval > hi) return false;
        out = sval;
        return true;
    }

    bool eof_after_ws() {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        return c == -1;
    }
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

inline uint64_t pack_edge(int u, int v) {
    if (u > v) std::swap(u, v);
    return (static_cast<uint64_t>(static_cast<uint32_t>(u)) << 32) |
           static_cast<uint64_t>(static_cast<uint32_t>(v));
}

} // namespace

int main(int argc, char** argv) {
    if (argc < 3) fail();

    std::FILE* fin = std::fopen(argv[1], "rb");
    std::FILE* fout = std::fopen(argv[2], "rb");
    if (!fin || !fout) {
        if (fin) std::fclose(fin);
        if (fout) std::fclose(fout);
        fail();
    }

    SafeReader in(fin);
    SafeReader out(fout);

    long long N_ll = 0;
    if (!in.read_ll(N_ll, 4, 100000)) fail();
    int N = static_cast<int>(N_ll);

    std::vector<int> deg(N + 1, 0);
    std::vector<uint64_t> req_edges;
    req_edges.reserve(static_cast<size_t>(2 * N));

    for (int i = 1; i <= N - 1; ++i) {
        long long p_ll = 0;
        if (!in.read_ll(p_ll, 1, i)) fail();
        int u = static_cast<int>(p_ll);
        int v = i + 1;
        deg[u]++;
        deg[v]++;
        req_edges.push_back(pack_edge(u, v));
    }

    std::vector<int> leaves;
    for (int i = 1; i <= N; ++i) {
        if (deg[i] == 1) leaves.push_back(i);
    }
    int k = static_cast<int>(leaves.size());
    if (k >= 2) {
        for (int i = 0; i < k; ++i) {
            int u = leaves[i];
            int v = leaves[(i + 1) % k];
            if (u != v) req_edges.push_back(pack_edge(u, v));
        }
    }

    std::sort(req_edges.begin(), req_edges.end());
    req_edges.erase(std::unique(req_edges.begin(), req_edges.end()), req_edges.end());

    long long K_ll = 0;
    if (!out.read_ll(K_ll, 1, 4LL * N)) fail();
    int K = static_cast<int>(K_ll);

    struct Bag {
        uint8_t sz;
        int el[4];
    };
    std::vector<Bag> bags(static_cast<size_t>(K) + 1);
    std::vector<int> cntV(N + 1, 0);

    for (int i = 1; i <= K; ++i) {
        long long sz_ll = 0;
        if (!out.read_ll(sz_ll, 0, 4)) fail();
        int sz = static_cast<int>(sz_ll);
        bags[i].sz = static_cast<uint8_t>(sz);
        for (int j = 0; j < sz; ++j) {
            long long v_ll = 0;
            if (!out.read_ll(v_ll, 1, N)) fail();
            int v = static_cast<int>(v_ll);
            for (int t = 0; t < j; ++t) {
                if (bags[i].el[t] == v) fail(); // duplicate element in set Xi
            }
            bags[i].el[j] = v;
            cntV[v]++;
        }
    }

    DSU dsu(K);
    std::vector<int> cntE(N + 1, 0);
    for (int i = 0; i < K - 1; ++i) {
        long long a_ll = 0, b_ll = 0;
        if (!out.read_ll(a_ll, 1, K) || !out.read_ll(b_ll, 1, K)) fail();
        int a = static_cast<int>(a_ll);
        int b = static_cast<int>(b_ll);
        if (a == b || !dsu.unite(a, b)) fail();

        const Bag& ba = bags[a];
        const Bag& bb = bags[b];
        for (int p = 0; p < ba.sz; ++p) {
            for (int q = 0; q < bb.sz; ++q) {
                if (ba.el[p] == bb.el[q]) {
                    cntE[ba.el[p]]++;
                }
            }
        }
    }

    if (!out.eof_after_ws()) fail();

    // Every Sj must be non-empty and connected in the new tree:
    // Since T[Sj] is a forest, it is connected and non-empty iff |Sj| >= 1 and |E(T[Sj])| == |Sj| - 1.
    for (int j = 1; j <= N; ++j) {
        if (cntV[j] < 1 || cntE[j] != cntV[j] - 1) fail();
    }

    // Check every KOI City road (u, v) is contained in at least one bag Xi.
    size_t E = req_edges.size();
    std::vector<uint8_t> covered(E, 0);
    size_t covered_cnt = 0;

    for (int i = 1; i <= K; ++i) {
        const Bag& b = bags[i];
        for (int p = 0; p < b.sz; ++p) {
            for (int q = p + 1; q < b.sz; ++q) {
                uint64_t key = pack_edge(b.el[p], b.el[q]);
                auto it = std::lower_bound(req_edges.begin(), req_edges.end(), key);
                if (it != req_edges.end() && *it == key) {
                    size_t idx = static_cast<size_t>(it - req_edges.begin());
                    if (!covered[idx]) {
                        covered[idx] = 1;
                        covered_cnt++;
                    }
                }
            }
        }
    }

    if (covered_cnt != E) fail();

    std::fclose(fin);
    std::fclose(fout);

    double pts = 0.0;
    if (K_ll >= 3LL * N_ll) {
        pts = 60.0 * std::max(0.0, static_cast<double>(5LL * N_ll - K_ll) / static_cast<double>(2LL * N_ll));
    } else {
        double r = static_cast<double>(3LL * N_ll) / static_cast<double>(K_ll);
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    finish(pts);
}
