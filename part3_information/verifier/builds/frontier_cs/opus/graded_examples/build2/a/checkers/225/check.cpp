// Checker for 225 (Set Merging).
// usage: check <input> <contestant output> <reference (unused)>
// Sets are tracked as (size, min, max, two independent 64-bit additive hashes of their elements).
// A merge requires g(S_u) < f(S_v), so the operands are disjoint and the union's hash is the sum.
#include "reader.h"
#include <vector>
#include <algorithm>
#include <cstdint>

static uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

struct SetInfo { uint64_t h1, h2; uint16_t mn, mx; uint16_t sz; };

int main(int argc, char** argv) {
    if (argc < 3) finishPoints(0, "usage error");
    TokReader in;
    if (!in.load(argv[1], 1u << 28)) finishPoints(0, "cannot read input");
    long long n, q;
    if (!in.readInt(n) || !in.readInt(q) || n < 1 || n > 65535) finishPoints(0, "bad input");
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long v; in.readInt(v); a[i] = (int)v; }
    std::vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; i++) { long long l, r; in.readInt(l); in.readInt(r); ql[i] = (int)l; qr[i] = (int)r; }

    uint64_t seed = 0x5eed1234abcdULL;
    std::vector<uint64_t> V1(n + 1), V2(n + 1);
    for (int v = 1; v <= n; v++) { V1[v] = splitmix(seed); V2[v] = splitmix(seed); }

    const long long CAP = 2200000;
    TokReader out;
    if (!out.load(argv[2], 96u << 20)) finishPoints(0, "cannot read output");
    if (out.tooBig) finishPoints(0, "output too large");
    long long cntE;
    if (!out.readInt(cntE, n, CAP)) finishPoints(0, "cnt_E missing or not in [n, 2.2e6]");
    std::vector<SetInfo> S(cntE + 1);
    for (int i = 1; i <= n; i++) S[i] = {V1[a[i]], V2[a[i]], (uint16_t)a[i], (uint16_t)a[i], 1};
    char msg[256];
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!out.readInt(u, 1, c - 1) || !out.readInt(v, 1, c - 1)) {
            std::snprintf(msg, sizeof msg, "operation creating set %lld: missing token or index not in [1,%lld]", c, c - 1);
            finishPoints(0, msg);
        }
        const SetInfo& A = S[u];
        const SetInfo& B = S[v];
        if (!(A.mx < B.mn)) {
            std::snprintf(msg, sizeof msg, "operation creating set %lld: g(S_%lld)=%d is not < f(S_%lld)=%d", c, u, A.mx, v, B.mn);
            finishPoints(0, msg);
        }
        S[c] = {A.h1 + B.h1, A.h2 + B.h2, A.mn, B.mx, (uint16_t)(A.sz + B.sz)};
    }
    std::vector<uint64_t> P1(n + 1, 0), P2(n + 1, 0);
    for (int i = 1; i <= n; i++) { P1[i] = P1[i - 1] + V1[a[i]]; P2[i] = P2[i - 1] + V2[a[i]]; }
    for (long long i = 0; i < q; i++) {
        long long k;
        if (!out.readInt(k, 1, cntE)) {
            std::snprintf(msg, sizeof msg, "answer %lld: missing or not in [1, cnt_E]", i + 1);
            finishPoints(0, msg);
        }
        int l = ql[i], r = qr[i];
        const SetInfo& s = S[k];
        if (s.sz != r - l + 1 || s.h1 != P1[r] - P1[l - 1] || s.h2 != P2[r] - P2[l - 1]) {
            std::snprintf(msg, sizeof msg, "answer %lld: S_%lld is not the required set for [%d,%d]", i + 1, k, l, r);
            finishPoints(0, msg);
        }
    }
    if (!out.eof()) finishPoints(0, "extra data after the answers");
    double x = (double)cntE;
    double Plow = 100.0 * (1.0 - x / 2200000.0);
    double P = (Plow <= 60) ? std::max(0.0, Plow) : std::min(100.0, 60.0 + std::log(880000.0 / x));
    std::snprintf(msg, sizeof msg, "ok: cnt_E=%lld", cntE);
    finishPoints(P, msg);
}
