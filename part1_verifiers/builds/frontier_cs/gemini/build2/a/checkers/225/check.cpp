#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <random>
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

struct Word4 {
    uint64_t w[4];
};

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

    long long n_ll = 0, q_ll = 0;
    if (!in.read_ll(n_ll, 1, 4096) || !in.read_ll(q_ll, 1, 65536)) fail();
    int n = static_cast<int>(n_ll);
    int q = static_cast<int>(q_ll);

    std::vector<uint16_t> a(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long v = 0;
        if (!in.read_ll(v, 1, n)) fail();
        a[i] = static_cast<uint16_t>(v);
    }

    std::vector<uint16_t> ql(q), qr(q);
    for (int i = 0; i < q; ++i) {
        long long l = 0, r = 0;
        if (!in.read_ll(l, 1, n) || !in.read_ll(r, l, n)) fail();
        ql[i] = static_cast<uint16_t>(l);
        qr[i] = static_cast<uint16_t>(r);
    }
    std::fclose(fin);

    static constexpr long long MAX_CNT = 2200000LL;
    long long cntE_ll = 0;
    if (!out.read_ll(cntE_ll, n, MAX_CNT)) fail();
    uint32_t cntE = static_cast<uint32_t>(cntE_ll);

    std::vector<uint32_t> u_op(cntE + 1, 0), v_op(cntE + 1, 0);
    std::vector<uint16_t> f_val(cntE + 1, 0), g_val(cntE + 1, 0), sz_val(cntE + 1, 0);

    for (int i = 1; i <= n; ++i) {
        f_val[i] = a[i];
        g_val[i] = a[i];
        sz_val[i] = 1;
    }

    for (uint32_t w = static_cast<uint32_t>(n) + 1; w <= cntE; ++w) {
        long long u_ll = 0, v_ll = 0;
        if (!out.read_ll(u_ll, 1, static_cast<long long>(w) - 1) ||
            !out.read_ll(v_ll, 1, static_cast<long long>(w) - 1)) {
            fail();
        }
        uint32_t u = static_cast<uint32_t>(u_ll);
        uint32_t v = static_cast<uint32_t>(v_ll);
        if (!(g_val[u] < f_val[v])) fail();
        u_op[w] = u;
        v_op[w] = v;
        f_val[w] = f_val[u];
        g_val[w] = g_val[v];
        sz_val[w] = static_cast<uint16_t>(sz_val[u] + sz_val[v]);
    }

    std::vector<uint32_t> qk(q);
    std::vector<uint8_t> used(cntE + 1, 0);
    for (int i = 0; i < q; ++i) {
        long long k_ll = 0;
        if (!out.read_ll(k_ll, 1, cntE_ll)) fail();
        uint32_t k = static_cast<uint32_t>(k_ll);
        qk[i] = k;
        if (sz_val[k] != static_cast<uint16_t>(qr[i] - ql[i] + 1)) fail();
        used[k] = 1;
    }
    if (!out.eof_after_ws()) fail();
    std::fclose(fout);

    // Mark only sets reachable from queried k_i.
    for (uint32_t w = cntE; w > static_cast<uint32_t>(n); --w) {
        if (used[w]) {
            used[u_op[w]] = 1;
            used[v_op[w]] = 1;
        }
    }

    // Fast 128-bit randomized Zobrist XOR pre-check to reject invalid outputs instantly.
    {
        uint64_t seed = static_cast<uint64_t>(
            std::chrono::steady_clock::now().time_since_epoch().count());
        std::random_device rd;
        seed ^= (static_cast<uint64_t>(rd()) << 32) ^ static_cast<uint64_t>(rd());
        std::mt19937_64 rng(seed);
        std::vector<uint64_t> z1(n + 1), z2(n + 1);
        for (int v = 1; v <= n; ++v) {
            z1[v] = rng();
            z2[v] = rng();
        }
        std::vector<uint64_t> pref1(n + 1, 0), pref2(n + 1, 0);
        for (int i = 1; i <= n; ++i) {
            pref1[i] = pref1[i - 1] ^ z1[a[i]];
            pref2[i] = pref2[i - 1] ^ z2[a[i]];
        }
        std::vector<uint64_t> h1(cntE + 1, 0), h2(cntE + 1, 0);
        for (int i = 1; i <= n; ++i) {
            h1[i] = z1[a[i]];
            h2[i] = z2[a[i]];
        }
        for (uint32_t w = static_cast<uint32_t>(n) + 1; w <= cntE; ++w) {
            if (!used[w]) continue;
            h1[w] = h1[u_op[w]] ^ h1[v_op[w]];
            h2[w] = h2[u_op[w]] ^ h2[v_op[w]];
        }
        for (int i = 0; i < q; ++i) {
            uint32_t k = qk[i];
            if (h1[k] != (pref1[qr[i]] ^ pref1[ql[i] - 1]) ||
                h2[k] != (pref2[qr[i]] ^ pref2[ql[i] - 1])) {
                fail();
            }
        }
    }

    // Exact deterministic verification in 256-bit chunks (at most 16 passes for n <= 4096).
    std::vector<Word4> mask(cntE + 1);
    std::vector<Word4> pref(n + 1);
    int num_chunks = (n + 255) / 256;

    for (int chunk = 0; chunk < num_chunks; ++chunk) {
        uint16_t lo = static_cast<uint16_t>(chunk * 256 + 1);
        uint16_t hi = static_cast<uint16_t>(std::min(n, (chunk + 1) * 256));

        pref[0] = {{0, 0, 0, 0}};
        for (int i = 1; i <= n; ++i) {
            pref[i] = pref[i - 1];
            Word4 m = {{0, 0, 0, 0}};
            uint16_t val = a[i];
            if (val >= lo && val <= hi) {
                uint16_t bit = static_cast<uint16_t>(val - lo);
                uint64_t bmask = 1ULL << (bit & 63);
                m.w[bit >> 6] = bmask;
                pref[i].w[bit >> 6] ^= bmask;
            }
            mask[i] = m;
        }

        for (uint32_t w = static_cast<uint32_t>(n) + 1; w <= cntE; ++w) {
            if (!used[w]) continue;
            if (g_val[w] < lo || f_val[w] > hi) {
                mask[w] = {{0, 0, 0, 0}};
                continue;
            }
            const Word4& mu = mask[u_op[w]];
            const Word4& mv = mask[v_op[w]];
            mask[w].w[0] = mu.w[0] | mv.w[0];
            mask[w].w[1] = mu.w[1] | mv.w[1];
            mask[w].w[2] = mu.w[2] | mv.w[2];
            mask[w].w[3] = mu.w[3] | mv.w[3];
        }

        for (int i = 0; i < q; ++i) {
            uint32_t k = qk[i];
            const Word4& got = mask[k];
            const Word4& pr = pref[qr[i]];
            const Word4& pl = pref[ql[i] - 1];
            if (got.w[0] != (pr.w[0] ^ pl.w[0]) ||
                got.w[1] != (pr.w[1] ^ pl.w[1]) ||
                got.w[2] != (pr.w[2] ^ pl.w[2]) ||
                got.w[3] != (pr.w[3] ^ pl.w[3])) {
                fail();
            }
        }
    }

    double pts = 0.0;
    if (cntE_ll >= 880000LL) {
        pts = std::max(0.0, 100.0 * (2200000.0 - static_cast<double>(cntE_ll)) / 2200000.0);
    } else {
        double r = 880000.0 / static_cast<double>(cntE_ll);
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    finish(pts);
}
