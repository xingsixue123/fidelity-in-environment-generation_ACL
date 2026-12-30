// Problem 27: rectangle-free point set in an n x m grid.  No reference file needed.
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n, m;
    if (fscanf(fi, "%lld %lld", &n, &m) != 2) reject("bad input");
    fclose(fi);
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    if (!tk.next() || tk.tooLong) reject("empty output");
    ll k;
    if (!parse_ll(tk.tok, k)) reject("k not an integer");
    if (k < 0 || k > n * m) reject("k out of range");
    std::vector<int> R(k), C(k);
    std::vector<char> used((size_t)(n * m), 0);
    for (ll i = 0; i < k; i++) {
        ll r, c;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, r)) reject("missing/bad row");
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, c)) reject("missing/bad column");
        if (r < 1 || r > n || c < 1 || c > m) reject("coordinate out of range");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) reject("duplicate point");
        used[id] = 1;
        R[i] = (int)(r - 1); C[i] = (int)(c - 1);
    }
    if (!tk.atEOF()) reject("extra tokens after the k points");
    // rectangle test: pair up along the smaller dimension
    bool swapDims = (n < m);  // pair over rows (small), lines are columns
    ll small = std::min(n, m), big = std::max(n, m);
    std::vector<std::vector<int>> lines(big);
    for (ll i = 0; i < k; i++) {
        if (!swapDims) lines[R[i]].push_back(C[i]);   // n>=m: lines = rows, items = columns (small dim)
        else lines[C[i]].push_back(R[i]);             // n<m: lines = columns, items = rows (small dim)
    }
    std::vector<char> seen((size_t)small * small, 0);
    for (ll l = 0; l < big; l++) {
        auto& v = lines[l];
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                int x = v[a], y = v[b];
                if (x > y) std::swap(x, y);
                size_t id = (size_t)x * small + y;
                if (seen[id]) reject("four points form an axis-parallel rectangle");
                seen[id] = 1;
            }
    }
    // scoring
    long double N = (long double)n, M = (long double)m;
    long double u1 = N * sqrtl(M) + M, u2 = M * sqrtl(N) + N, u3 = N * M;
    long double Ul = std::min(u1, std::min(u2, u3));
    double U = (double)floorl(Ul + 1e-9L);
    if (U <= 0) U = 1;
    double a = 0.9 * U;
    double x = (double)k;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * U)));
    double P;
    if (L <= 60.0 || x <= 0) P = L;
    else P = std::min(100.0, 60.0 + log(x / a));
    printf("k=%lld U=%.0f a=%.1f\n", k, U, a);
    finish(P);
}
