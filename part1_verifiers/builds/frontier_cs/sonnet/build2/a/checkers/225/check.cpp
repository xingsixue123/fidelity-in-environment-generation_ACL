// Problem 225: build sets by merging (g(A) < f(B)) so that q range-sets exist; minimise the final set count.
#include "common.h"
using namespace std;
typedef unsigned long long u64;

static u64 splitmix(u64& s) {
    u64 z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

struct SetInfo {
    u64 h1, h2;   // additive random hash of the elements (sets are always disjoint unions)
    int mn, mx, sz;
};

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int n = (int)in.needLL("n");
    int q = (int)in.needLL("q");
    vector<int> a(n);
    for (int i = 0; i < n; i++) a[i] = (int)in.needLL("a_i");
    vector<int> L(q), R(q);
    for (int i = 0; i < q; i++) {
        L[i] = (int)in.needLL("l");
        R[i] = (int)in.needLL("r");
    }
    // random 128-bit hash per value, seeded from several entropy sources
    u64 seed = chrono::high_resolution_clock::now().time_since_epoch().count();
    {
        random_device rd;
        seed ^= ((u64)rd() << 32) ^ rd();
        seed ^= (u64)(uintptr_t)&seed * 0x9e3779b97f4a7c15ULL;
    }
    vector<u64> r1(n + 1), r2(n + 1);
    for (int v = 1; v <= n; v++) {
        r1[v] = splitmix(seed);
        r2[v] = splitmix(seed);
    }
    const long long LIM = 2200000;
    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long cnt = out.needLL("cnt_E");
    if (cnt < n || cnt > LIM) fail("cnt_E out of range [n, 2.2e6]");
    vector<SetInfo> sets;
    sets.reserve(cnt);
    for (int i = 0; i < n; i++) sets.push_back({r1[a[i]], r2[a[i]], a[i], a[i], 1});
    for (long long c = n; c < cnt; c++) {
        long long u = out.needLL("u"), v = out.needLL("v");
        if (u < 1 || v < 1 || u > (long long)sets.size() || v > (long long)sets.size())
            fail("operation " + to_string(c - n + 1) + ": index out of range");
        const SetInfo& A = sets[u - 1];
        const SetInfo& B = sets[v - 1];
        if (!(A.mx < B.mn)) fail("operation " + to_string(c - n + 1) + ": g(S_u) < f(S_v) violated");
        sets.push_back({A.h1 + B.h1, A.h2 + B.h2, A.mn, B.mx, A.sz + B.sz});
    }
    // required sets: prefix hashes
    vector<u64> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 0; i < n; i++) {
        p1[i + 1] = p1[i] + r1[a[i]];
        p2[i + 1] = p2[i] + r2[a[i]];
    }
    // sparse tables for range min / max
    int LG = 1;
    while ((1 << LG) <= n) LG++;
    vector<vector<int>> smn(LG, vector<int>(n)), smx(LG, vector<int>(n));
    smn[0] = a;
    smx[0] = a;
    for (int j = 1; j < LG; j++)
        for (int i = 0; i + (1 << j) <= n; i++) {
            smn[j][i] = min(smn[j - 1][i], smn[j - 1][i + (1 << (j - 1))]);
            smx[j][i] = max(smx[j - 1][i], smx[j - 1][i + (1 << (j - 1))]);
        }
    for (int i = 0; i < q; i++) {
        long long k = out.needLL("k_i");
        if (k < 1 || k > cnt) fail("k_i out of range");
        int l = L[i] - 1, r = R[i] - 1;
        int len = r - l + 1;
        int j = 31 - __builtin_clz(len);
        int mn = min(smn[j][l], smn[j][r - (1 << j) + 1]);
        int mx = max(smx[j][l], smx[j][r - (1 << j) + 1]);
        const SetInfo& S = sets[k - 1];
        if (S.sz != len || S.mn != mn || S.mx != mx || S.h1 != p1[r + 1] - p1[l] || S.h2 != p2[r + 1] - p2[l])
            fail("requirement " + to_string(i + 1) + " is not satisfied by S_" + to_string(k));
    }
    if (!out.atEOF()) fail("trailing garbage");
    double x = (double)cnt;
    double plow = 100.0 * (1.0 - x / 2200000.0);
    if (plow <= 60.0) return max(0.0, plow);
    return upperBranch(880000.0, x);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
