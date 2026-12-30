#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <random>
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
        return skip_ws() == EOF;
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

static inline uint64_t splitmix64(uint64_t& x) {
    uint64_t z = (x += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastScanner fin(argv[1]);
    FastScanner fout(argv[2]);
    if (!fin.ok() || !fout.ok()) finish(0.0);

    long long n_ll = 0, q_ll = 0;
    if (!fin.read_ll(n_ll) || !fin.read_ll(q_ll)) finish(0.0);
    if (n_ll < 1 || n_ll > 4096 || q_ll < 1 || q_ll > 65536) finish(0.0);
    const int n = static_cast<int>(n_ll);
    const int q = static_cast<int>(q_ll);

    std::vector<uint16_t> a(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long v = 0;
        if (!fin.read_ll(v) || v < 1 || v > n) finish(0.0);
        a[i] = static_cast<uint16_t>(v);
    }

    std::vector<uint16_t> ql(q), qr(q);
    for (int i = 0; i < q; ++i) {
        long long l = 0, r = 0;
        if (!fin.read_ll(l) || !fin.read_ll(r) || l < 1 || r > n || l > r) finish(0.0);
        ql[i] = static_cast<uint16_t>(l);
        qr[i] = static_cast<uint16_t>(r);
    }

    // Parse cnt_E first and validate bounds before allocating.
    static constexpr long long kMaxCnt = 2200000LL;
    long long cnt_E_ll = 0;
    if (!fout.read_ll(cnt_E_ll) || cnt_E_ll < n || cnt_E_ll > kMaxCnt) finish(0.0);
    const int cnt_E = static_cast<int>(cnt_E_ll);

    // Build 192-bit unpredictable Zobrist hash table for set verification.
    uint64_t seed = static_cast<uint64_t>(
        std::chrono::steady_clock::now().time_since_epoch().count());
    try {
        std::random_device rd;
        seed ^= (static_cast<uint64_t>(rd()) << 32) ^ static_cast<uint64_t>(rd());
    } catch (...) {
    }
    seed ^= static_cast<uint64_t>(n) * 0x9e3779b97f4a7c15ULL ^ static_cast<uint64_t>(q);

    std::vector<uint64_t> W0(n + 1), W1(n + 1), W2(n + 1);
    for (int v = 1; v <= n; ++v) {
        W0[v] = splitmix64(seed);
        W1[v] = splitmix64(seed);
        W2[v] = splitmix64(seed);
    }

    // Prefix hashes on permutation a[1..n] and Sparse Table for exact range min/max.
    std::vector<uint64_t> px0(n + 1, 0), px1(n + 1, 0), ps2(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        px0[i] = px0[i - 1] ^ W0[a[i]];
        px1[i] = px1[i - 1] ^ W1[a[i]];
        ps2[i] = ps2[i - 1] + W2[a[i]];
    }

    int LOG = 1;
    while ((1 << LOG) <= n) LOG++;
    std::vector<int> lg2(n + 1, 0);
    for (int i = 2; i <= n; ++i) lg2[i] = lg2[i >> 1] + 1;
    std::vector<std::vector<uint16_t>> st_min(LOG, std::vector<uint16_t>(n + 1));
    std::vector<std::vector<uint16_t>> st_max(LOG, std::vector<uint16_t>(n + 1));
    for (int i = 1; i <= n; ++i) {
        st_min[0][i] = a[i];
        st_max[0][i] = a[i];
    }
    for (int j = 1; j < LOG; ++j) {
        int half = 1 << (j - 1);
        int span = 1 << j;
        for (int i = 1; i + span - 1 <= n; ++i) {
            st_min[j][i] = std::min(st_min[j - 1][i], st_min[j - 1][i + half]);
            st_max[j][i] = std::max(st_max[j - 1][i], st_max[j - 1][i + half]);
        }
    }

    // Allocate set metadata arrays (~66 MB max at cnt_E = 2.2e6, well within 256 MB).
    std::vector<uint16_t> f(cnt_E + 1), g(cnt_E + 1), sz(cnt_E + 1);
    std::vector<uint64_t> h0(cnt_E + 1), h1(cnt_E + 1), h2(cnt_E + 1);

    for (int i = 1; i <= n; ++i) {
        f[i] = g[i] = a[i];
        sz[i] = 1;
        h0[i] = W0[a[i]];
        h1[i] = W1[a[i]];
        h2[i] = W2[a[i]];
    }

    for (int id = n + 1; id <= cnt_E; ++id) {
        long long u_ll = 0, v_ll = 0;
        if (!fout.read_ll(u_ll) || !fout.read_ll(v_ll)) finish(0.0);
        if (u_ll < 1 || u_ll >= id || v_ll < 1 || v_ll >= id) finish(0.0);
        int u = static_cast<int>(u_ll);
        int v = static_cast<int>(v_ll);
        if (!(g[u] < f[v])) finish(0.0);

        // Since g(S_u) < f(S_v), S_u and S_v are strictly disjoint.
        f[id] = f[u];
        g[id] = g[v];
        sz[id] = static_cast<uint16_t>(sz[u] + sz[v]);
        h0[id] = h0[u] ^ h0[v];
        h1[id] = h1[u] ^ h1[v];
        h2[id] = h2[u] + h2[v];
    }

    for (int i = 0; i < q; ++i) {
        long long k_ll = 0;
        if (!fout.read_ll(k_ll) || k_ll < 1 || k_ll > cnt_E) finish(0.0);
        int kid = static_cast<int>(k_ll);
        int l = ql[i], r = qr[i];
        int len = r - l + 1;
        int j = lg2[len];
        uint16_t req_min = std::min(st_min[j][l], st_min[j][r - (1 << j) + 1]);
        uint16_t req_max = std::max(st_max[j][l], st_max[j][r - (1 << j) + 1]);

        if (sz[kid] != len || f[kid] != req_min || g[kid] != req_max) finish(0.0);
        if (h0[kid] != (px0[r] ^ px0[l - 1])) finish(0.0);
        if (h1[kid] != (px1[r] ^ px1[l - 1])) finish(0.0);
        if (h2[kid] != (ps2[r] - ps2[l - 1])) finish(0.0);
    }

    if (!fout.expect_eof()) finish(0.0);

    // Scoring: a = 880000; P_low = 100 * (1 - cnt_E / 2200000); upper branch 60 + ln(880000 / cnt_E).
    static constexpr long long kRef = 880000LL;
    if (cnt_E >= kRef) {
        double p_low = 100.0 * (1.0 - static_cast<double>(cnt_E) / 2200000.0);
        finish(std::max(0.0, p_low));
    } else {
        double r = static_cast<double>(kRef) / static_cast<double>(cnt_E);
        finish(std::min(100.0, 60.0 + std::log(r)));
    }
}
