#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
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

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastReader in(argv[1]);
    if (!in.ok()) finish(0.0);

    // Max valid output: 2.2e6 lines (~36MB). Cap at 160MB.
    FastReader out(argv[2], 160ULL << 20);
    if (!out.ok()) finish(0.0);

    long long n_ll = 0, q_ll = 0;
    if (!in.read_ll(n_ll) || !in.read_ll(q_ll)) finish(0.0);
    if (n_ll < 1 || n_ll > 4096 || q_ll < 1 || q_ll > 65536) finish(0.0);
    int n = static_cast<int>(n_ll);
    int q = static_cast<int>(q_ll);

    std::vector<uint16_t> a(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long v = 0;
        if (!in.read_ll(v) || v < 1 || v > n) finish(0.0);
        a[i] = static_cast<uint16_t>(v);
    }

    std::vector<uint16_t> ql(q), qr(q);
    for (int i = 0; i < q; ++i) {
        long long l = 0, r = 0;
        if (!in.read_ll(l) || !in.read_ll(r) || l < 1 || r > n || l > r) finish(0.0);
        ql[i] = static_cast<uint16_t>(l);
        qr[i] = static_cast<uint16_t>(r);
    }

    constexpr long long MAX_CNT = 2200000LL;
    long long cnt_E_ll = 0;
    if (!out.read_ll(cnt_E_ll) || cnt_E_ll < n || cnt_E_ll > MAX_CNT) finish(0.0);
    int cnt_E = static_cast<int>(cnt_E_ll);

    std::vector<int32_t> op_u(cnt_E + 1, 0);
    std::vector<int32_t> op_v(cnt_E + 1, 0);
    std::vector<uint16_t> mn(cnt_E + 1);
    std::vector<uint16_t> mx(cnt_E + 1);
    std::vector<uint16_t> sz(cnt_E + 1);

    for (int i = 1; i <= n; ++i) {
        mn[i] = a[i];
        mx[i] = a[i];
        sz[i] = 1;
    }

    for (int t = n + 1; t <= cnt_E; ++t) {
        long long u_ll = 0, v_ll = 0;
        if (!out.read_ll(u_ll) || !out.read_ll(v_ll)) finish(0.0);
        if (u_ll < 1 || u_ll >= t || v_ll < 1 || v_ll >= t) finish(0.0);
        int u = static_cast<int>(u_ll);
        int v = static_cast<int>(v_ll);
        if (mx[u] >= mn[v]) finish(0.0);  // Must satisfy g(S_u) < f(S_v).
        op_u[t] = u;
        op_v[t] = v;
        mn[t] = mn[u];
        mx[t] = mx[v];
        sz[t] = static_cast<uint16_t>(sz[u] + sz[v]);
    }

    std::vector<int32_t> qk(q);
    for (int i = 0; i < q; ++i) {
        long long k_ll = 0;
        if (!out.read_ll(k_ll) || k_ll < 1 || k_ll > cnt_E) finish(0.0);
        int k = static_cast<int>(k_ll);
        if (sz[k] != static_cast<uint16_t>(qr[i] - ql[i] + 1)) finish(0.0);
        qk[i] = k;
    }

    if (out.has_more_tokens()) finish(0.0);

    // Free auxiliary metadata before exact segmented bitset verification (~55MB peak total).
    {
        std::vector<uint16_t>().swap(mn);
        std::vector<uint16_t>().swap(mx);
        std::vector<uint16_t>().swap(sz);
    }

    std::vector<uint64_t> lo_bits(cnt_E + 1);
    std::vector<uint64_t> hi_bits(cnt_E + 1);
    std::vector<uint64_t> pref_lo(n + 1);
    std::vector<uint64_t> pref_hi(n + 1);

    // Exact deterministic verification: 128 elements per pass (at most 32 passes for n <= 4096).
    for (int base = 1; base <= n; base += 128) {
        pref_lo[0] = 0;
        pref_hi[0] = 0;
        for (int i = 1; i <= n; ++i) {
            uint64_t bl = 0, bh = 0;
            int val = a[i];
            if (val >= base && val < base + 128) {
                int off = val - base;
                if (off < 64) bl = 1ULL << off;
                else bh = 1ULL << (off - 64);
            }
            lo_bits[i] = bl;
            hi_bits[i] = bh;
            pref_lo[i] = pref_lo[i - 1] ^ bl;
            pref_hi[i] = pref_hi[i - 1] ^ bh;
        }
        for (int t = n + 1; t <= cnt_E; ++t) {
            int u = op_u[t];
            int v = op_v[t];
            lo_bits[t] = lo_bits[u] | lo_bits[v];
            hi_bits[t] = hi_bits[u] | hi_bits[v];
        }
        for (int i = 0; i < q; ++i) {
            uint64_t exp_lo = pref_lo[qr[i]] ^ pref_lo[ql[i] - 1];
            uint64_t exp_hi = pref_hi[qr[i]] ^ pref_hi[ql[i] - 1];
            int k = qk[i];
            if (lo_bits[k] != exp_lo || hi_bits[k] != exp_hi) {
                finish(0.0);
            }
        }
    }

    if (cnt_E == 0) finish(100.0);

    constexpr long long A_REF = 880000LL;
    if (cnt_E >= A_REF) {
        double P_low = 100.0 * (1.0 - static_cast<double>(cnt_E) / 2200000.0);
        finish(std::max(0.0, P_low));
    } else {
        double P = std::min(100.0, 60.0 + std::log(static_cast<double>(A_REF) / static_cast<double>(cnt_E)));
        finish(P);
    }
}
