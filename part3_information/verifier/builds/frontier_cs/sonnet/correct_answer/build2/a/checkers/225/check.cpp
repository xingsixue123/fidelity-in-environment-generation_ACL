// Checker for problem 225 (set merging).  usage: check <input> <output> <reference(unused)>
#include "reader.h"
using namespace std;
typedef unsigned long long u64;

static u64 splitmix(u64 x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long n, q;
        if (!in.readInt(n) || !in.readInt(q) || n < 1 || q < 1 || n > 100000 || q > 1000000) { puts("bad input"); emit_points(0); return 0; }
        vector<int> a(n + 1);
        for (int i = 1; i <= n; i++) { long long v; if (!in.readInt(v) || v < 1 || v > n) { puts("bad input"); emit_points(0); return 0; } a[i] = (int)v; }
        vector<int> L(q), R(q);
        for (int i = 0; i < q; i++) {
            long long l, r;
            if (!in.readInt(l) || !in.readInt(r) || l < 1 || r > n || l > r) { puts("bad input"); emit_points(0); return 0; }
            L[i] = (int)l; R[i] = (int)r;
        }
        vector<u64> w(n + 1), pref(n + 1, 0);
        for (int v = 1; v <= n; v++) w[v] = splitmix(0x1234567ULL * 1000003ULL + v);
        for (int i = 1; i <= n; i++) pref[i] = pref[i - 1] + w[a[i]];

        Reader out(argv[2], (size_t)1 << 28);
        if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
        long long cnt;
        if (!out.readInt(cnt)) { puts("missing cnt_E"); emit_points(0); return 0; }
        const long long LIM = 2200000;
        if (cnt < n || cnt > LIM) { printf("cnt_E=%lld out of range\n", cnt); emit_points(0); return 0; }
        vector<int16_t> mn(cnt + 1), mx(cnt + 1), sz(cnt + 1);
        vector<u64> hs(cnt + 1);
        for (int i = 1; i <= n; i++) { mn[i] = mx[i] = (int16_t)a[i]; sz[i] = 1; hs[i] = w[a[i]]; }
        // note: n <= 4096 in the real tests, so int16_t suffices; guard for larger n
        if (n > 32000) { puts("n too large for this checker"); emit_points(0); return 0; }
        long long cur = n;
        for (long long i = 0; i < cnt - n; i++) {
            long long u, v;
            if (!out.readInt(u) || !out.readInt(v)) { printf("truncated at operation %lld\n", i + 1); emit_points(0); return 0; }
            if (u < 1 || v < 1 || u > cur || v > cur) { printf("operation %lld: bad indices %lld %lld (cnt=%lld)\n", i + 1, u, v, cur); emit_points(0); return 0; }
            if (!(mx[u] < mn[v])) { printf("operation %lld: g(S_u) >= f(S_v)\n", i + 1); emit_points(0); return 0; }
            cur++;
            mn[cur] = mn[u]; mx[cur] = mx[v]; sz[cur] = (int16_t)(sz[u] + sz[v]); hs[cur] = hs[u] + hs[v];
        }
        for (int i = 0; i < q; i++) {
            long long k;
            if (!out.readInt(k)) { puts("truncated answer list"); emit_points(0); return 0; }
            if (k < 1 || k > cnt) { printf("answer %d: index %lld out of range\n", i + 1, k); emit_points(0); return 0; }
            int len = R[i] - L[i] + 1;
            u64 want = pref[R[i]] - pref[L[i] - 1];
            if (sz[k] != len || hs[k] != want) { printf("requirement %d (%d..%d) not satisfied by set %lld\n", i + 1, L[i], R[i], k); emit_points(0); return 0; }
        }
        if (!out.atEOF()) { puts("trailing garbage"); emit_points(0); return 0; }
        if (out.overflow) { puts("output too large"); emit_points(0); return 0; }
        double x = (double)cnt;
        double Plow = 100.0 * (1.0 - x / 2200000.0), P;
        if (Plow <= 60) P = max(0.0, Plow); else P = min(100.0, 60 + log(880000.0 / x));
        printf("n=%lld q=%lld cnt_E=%lld\n", n, q, cnt);
        emit_points(P);
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
