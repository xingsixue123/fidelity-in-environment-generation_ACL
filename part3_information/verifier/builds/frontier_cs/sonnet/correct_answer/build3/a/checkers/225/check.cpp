// Checker for 225 "set merging": build sets by merging (g(A) < f(B)), answer q range queries.
// Sets are identified by (size, min, max, 128-bit random multiset hash); a union of A and B with g(A)<f(B) is disjoint,
// so hash(A∪B)=hash(A)+hash(B). Query equality is tested by comparing size and hash with the prefix sums of the range.
#include "ck.h"

static uint64_t sm(uint64_t& s) {
    uint64_t z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in, out;
    if (!readFile(argv[1], in, 1 << 27)) fail("cannot read input");
    if (!readFile(argv[2], out, 160u << 20)) fail("output unreadable or too large");
    Tok ti(in), to(out);
    long long n, q;
    if (!ti.nextInt(n) || !ti.nextInt(q) || n < 1 || q < 1) fail("bad input");
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) { long long v; if (!ti.nextInt(v) || v < 1 || v > n) fail("bad input"); a[i] = (int)v; }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; i++) {
        long long l, r;
        if (!ti.nextInt(l) || !ti.nextInt(r) || l < 1 || r < l || r > n) fail("bad input");
        ql[i] = (int)l; qr[i] = (int)r;
    }
    // random hashes per value
    uint64_t seed = 0x123456789abcdefULL;
    vector<uint64_t> h1(n + 1), h2(n + 1);
    for (int v = 1; v <= n; v++) { h1[v] = sm(seed); h2[v] = sm(seed); }
    vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + h1[a[i]]; p2[i] = p2[i - 1] + h2[a[i]]; }

    long long cntE;
    if (!to.nextInt(cntE)) fail("missing cnt");
    const long long LIM = 2200000;
    if (cntE < n || cntE > LIM) fail("cnt out of range");
    // set data
    vector<int> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    vector<uint64_t> s1(cntE + 1), s2(cntE + 1);
    for (int i = 1; i <= n; i++) { mn[i] = mx[i] = a[i]; sz[i] = 1; s1[i] = h1[a[i]]; s2[i] = h2[a[i]]; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!to.nextInt(u) || !to.nextInt(v)) fail("truncated operations");
        if (u < 1 || v < 1 || u >= c || v >= c) fail("operand out of range");
        if (!(mx[u] < mn[v])) fail("merge condition g(A)<f(B) violated");
        mn[c] = mn[u]; mx[c] = mx[v]; sz[c] = sz[u] + sz[v]; s1[c] = s1[u] + s1[v]; s2[c] = s2[u] + s2[v];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (!to.nextInt(k) || k < 1 || k > cntE) fail("bad set id in answers");
        int len = qr[i] - ql[i] + 1;
        if (sz[k] != len || s1[k] != p1[qr[i]] - p1[ql[i] - 1] || s2[k] != p2[qr[i]] - p2[ql[i] - 1])
            fail("a required set does not match");
    }
    if (!to.atEnd()) fail("trailing garbage");
    double x = (double)cntE, P;
    double Pl = 100.0 * (1.0 - x / 2200000.0);
    if (Pl <= 60.0) P = max(0.0, Pl);
    else P = min(100.0, 60.0 + log(880000.0 / x));
    char msg[100]; snprintf(msg, sizeof msg, "ok cnt=%lld", cntE);
    emit(P, msg);
}
