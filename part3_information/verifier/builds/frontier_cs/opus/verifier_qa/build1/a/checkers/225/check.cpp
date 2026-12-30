// Checker for problem 225 (set merging).
// Output: cnt_E, then cnt_E-n merge ops (u v), then q set ids. Sets are tracked by
// (min, max, size, two independent 64-bit random sum-hashes); merges are only allowed between
// disjoint sets (g(S_u) < f(S_v)), so set union == hash sum exactly. A required set matches iff
// size, min, max and both hashes equal those of {a_l..a_r}.
#include "checklib.h"
#include <algorithm>
#include <cstdint>
using namespace chk;

static uint64_t splitmix(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

struct SetInfo {
    uint64_t h1, h2;
    int32_t size;
    uint16_t mn, mx;
};

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int n, q;
    if (fscanf(fin, "%d %d", &n, &q) != 2 || n < 1 || n > 65535 || q < 1) grader_fail("bad input");
    std::vector<int> a(n + 1);
    for (int i = 1; i <= n; ++i)
        if (fscanf(fin, "%d", &a[i]) != 1 || a[i] < 1 || a[i] > n) grader_fail("bad input");
    std::vector<int> L(q), R(q);
    for (int i = 0; i < q; ++i)
        if (fscanf(fin, "%d %d", &L[i], &R[i]) != 2 || L[i] < 1 || L[i] > R[i] || R[i] > n)
            grader_fail("bad input");
    fclose(fin);

    const long long LIMIT = 2200000;
    uint64_t seed = 0x5EED1234ABCDULL;
    std::vector<uint64_t> H1(n + 1), H2(n + 1);
    for (int v = 1; v <= n; ++v) { H1[v] = splitmix(seed); H2[v] = splitmix(seed); }

    TokenReader tr(argv[2]);
    if (!tr.ok()) invalid("cannot open output");
    std::string tok;
    long long cnt;
    if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, n, LIMIT, cnt))
        invalid("first token must be cnt_E with n <= cnt_E <= 2.2e6");

    std::vector<SetInfo> S;
    S.reserve(cnt + 1);
    S.push_back(SetInfo{0, 0, 0, 0, 0});  // index 0 unused
    for (int i = 1; i <= n; ++i)
        S.push_back(SetInfo{H1[a[i]], H2[a[i]], 1, (uint16_t)a[i], (uint16_t)a[i]});

    for (long long id = n + 1; id <= cnt; ++id) {
        long long u, v;
        long long cur = id - 1;  // cnt before this operation
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, cur, u))
            invalid("merge " + std::to_string(id - n) + ": bad u");
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, cur, v))
            invalid("merge " + std::to_string(id - n) + ": bad v");
        const SetInfo& A = S[u];
        const SetInfo& B = S[v];
        if (!(A.mx < B.mn)) invalid("merge " + std::to_string(id - n) + ": g(S_u) >= f(S_v)");
        S.push_back(SetInfo{A.h1 + B.h1, A.h2 + B.h2, A.size + B.size, A.mn, B.mx});
    }

    // Required sets: prefix sums of the hashes over positions, min/max via sparse tables.
    std::vector<uint64_t> P1(n + 1, 0), P2(n + 1, 0);
    for (int i = 1; i <= n; ++i) { P1[i] = P1[i - 1] + H1[a[i]]; P2[i] = P2[i - 1] + H2[a[i]]; }
    int LOG = 1;
    while ((1 << LOG) <= n) ++LOG;
    std::vector<std::vector<int>> mn(LOG, std::vector<int>(n + 1)), mx(LOG, std::vector<int>(n + 1));
    for (int i = 1; i <= n; ++i) mn[0][i] = mx[0][i] = a[i];
    for (int k = 1; k < LOG; ++k)
        for (int i = 1; i + (1 << k) - 1 <= n; ++i) {
            mn[k][i] = std::min(mn[k - 1][i], mn[k - 1][i + (1 << (k - 1))]);
            mx[k][i] = std::max(mx[k - 1][i], mx[k - 1][i + (1 << (k - 1))]);
        }
    for (int i = 0; i < q; ++i) {
        long long k;
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, cnt, k))
            invalid("requirement " + std::to_string(i + 1) + ": bad set id");
        int l = L[i], r = R[i];
        int len = r - l + 1;
        int lg = 31 - __builtin_clz(len);
        int qmn = std::min(mn[lg][l], mn[lg][r - (1 << lg) + 1]);
        int qmx = std::max(mx[lg][l], mx[lg][r - (1 << lg) + 1]);
        const SetInfo& X = S[k];
        if (X.size != len || X.mn != qmn || X.mx != qmx || X.h1 != P1[r] - P1[l - 1] ||
            X.h2 != P2[r] - P2[l - 1])
            invalid("requirement " + std::to_string(i + 1) + ": set " + std::to_string(k) +
                    " differs from the required set");
    }
    if (!tr.onlyWhitespaceLeft()) invalid("extra output after the q set ids");

    double c = (double)cnt;
    double Plow = 100.0 * (1.0 - c / 2200000.0);
    char msg[128];
    snprintf(msg, sizeof msg, "OK cnt_E=%lld", cnt);
    finish(score_min(c, 880000.0, Plow), msg);
}
