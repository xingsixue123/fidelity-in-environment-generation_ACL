// Checker for problem 225 (merging sets with g(A) < f(B)).
// Sets are represented by (min, max, size, two random 64-bit additive hashes).
#include <bits/stdc++.h>
#include "tokreader.h"
using namespace std;

static uint64_t sm(uint64_t& x) { uint64_t z = (x += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31); }

int main(int argc, char** argv) {
    if (argc < 3) emit_points(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) emit_points(0);
    int n, q; if (fscanf(fi, "%d %d", &n, &q) != 2) emit_points(0);
    vector<int> a(n + 1);
    for (int i = 1; i <= n; i++) if (fscanf(fi, "%d", &a[i]) != 1) emit_points(0);
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; i++) if (fscanf(fi, "%d %d", &ql[i], &qr[i]) != 2) emit_points(0);
    fclose(fi);

    uint64_t seed = 0x1234567887654321ULL;
    vector<uint64_t> r1(n + 1), r2(n + 1);
    for (int v = 1; v <= n; v++) { r1[v] = sm(seed); r2[v] = sm(seed); }
    vector<uint64_t> p1(n + 1, 0), p2(n + 1, 0);
    for (int i = 1; i <= n; i++) { p1[i] = p1[i - 1] + r1[a[i]]; p2[i] = p2[i - 1] + r2[a[i]]; }

    const long long LIM = 2200000;
    TokReader R(argv[2]);
    long long cntE;
    if (!R.readInt(cntE)) emit_points(0);
    if (cntE < n || cntE > LIM) emit_points(0);
    vector<int> mn(cntE + 1), mx(cntE + 1), sz(cntE + 1);
    vector<uint64_t> h1(cntE + 1), h2(cntE + 1);
    for (int i = 1; i <= n; i++) { mn[i] = mx[i] = a[i]; sz[i] = 1; h1[i] = r1[a[i]]; h2[i] = r2[a[i]]; }
    for (long long c = n + 1; c <= cntE; c++) {
        long long u, v;
        if (!R.readInt(u) || !R.readInt(v)) emit_points(0);
        if (u < 1 || u >= c || v < 1 || v >= c) emit_points(0);
        if (!(mx[u] < mn[v])) emit_points(0);
        mn[c] = mn[u]; mx[c] = mx[v]; sz[c] = sz[u] + sz[v];
        h1[c] = h1[u] + h1[v]; h2[c] = h2[u] + h2[v];
    }
    for (int i = 0; i < q; i++) {
        long long k;
        if (!R.readInt(k)) emit_points(0);
        if (k < 1 || k > cntE) emit_points(0);
        int l = ql[i], r = qr[i];
        if (sz[k] != r - l + 1 || h1[k] != p1[r] - p1[l - 1] || h2[k] != p2[r] - p2[l - 1]) emit_points(0);
    }
    if (!R.atEOF()) emit_points(0);
    double c = (double)cntE;
    if (cntE == 0) emit_points(100);
    double Plow = 100.0 * (1.0 - c / 2200000.0);
    if (Plow <= 60) emit_points(max(0.0, Plow));
    emit_points(min(100.0, 60.0 + log(880000.0 / c)));
}
