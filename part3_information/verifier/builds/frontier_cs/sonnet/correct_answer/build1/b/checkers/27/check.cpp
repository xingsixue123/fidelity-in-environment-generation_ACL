// Checker for problem 27: no-axis-parallel-rectangle point set in an n x m grid (maximise k).
#include "tok.h"
#include <vector>
#include <algorithm>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    exit(0);
}
static void bad(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); finish(0); }
    FILE* fi = fopen(argv[1], "r");
    if (!fi) { printf("cannot open input\n"); finish(0); }
    long long n, m;
    if (fscanf(fi, "%lld %lld", &n, &m) != 2) { printf("bad input\n"); finish(0); }
    fclose(fi);
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) bad("cannot open output");
    Tok tk(fo);
    string t;
    long long k;
    if (!tk.next(t) || !parse_ll(t, k)) bad("first token is not an integer k");
    if (k < 0 || k > n * m) bad("k out of range [0, n*m]");
    vector<int> R(k), C(k);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!tk.next(t) || !parse_ll(t, r)) bad("missing/bad row");
        if (!tk.next(t) || !parse_ll(t, c)) bad("missing/bad column");
        if (r < 1 || r > n || c < 1 || c > m) bad("coordinate out of range");
        R[i] = (int)(r - 1);
        C[i] = (int)(c - 1);
    }
    if (tk.has_more()) bad("extra tokens after the k points");
    // distinctness
    vector<char> seen((size_t)(n * m), 0);
    for (long long i = 0; i < k; i++) {
        size_t id = (size_t)R[i] * (size_t)m + (size_t)C[i];
        if (seen[id]) bad("duplicate point");
        seen[id] = 1;
    }
    // rectangle test: pick the short dimension a; group points by the long dimension; mark pairs of short coordinates.
    bool rowsShort = (n <= m);
    long long a = rowsShort ? n : m, b = rowsShort ? m : n;
    vector<vector<int>> line(b);
    for (long long i = 0; i < k; i++) {
        if (rowsShort) line[C[i]].push_back(R[i]);
        else line[R[i]].push_back(C[i]);
    }
    vector<char> pairSeen((size_t)(a * a), 0);
    for (long long l = 0; l < b; l++) {
        auto& v = line[l];
        size_t sz = v.size();
        for (size_t x = 0; x < sz; x++)
            for (size_t y = x + 1; y < sz; y++) {
                int p = v[x], q = v[y];
                if (p > q) swap(p, q);
                size_t id = (size_t)p * (size_t)a + (size_t)q;
                if (pairSeen[id]) bad("axis-parallel rectangle found");
                pairSeen[id] = 1;
            }
    }
    // scoring
    long double N = (long double)n, M = (long double)m;
    long double u1 = N * sqrtl(M) + M, u2 = M * sqrtl(N) + N, u3 = N * M;
    long double Uf = min(u1, min(u2, u3));
    long long U = (long long)floorl(Uf + 1e-9L);
    if (U < 1) U = 1;
    long double x = (long double)k;
    long double a60 = 0.9L * (long double)U;
    long double L = 100.0L * min((long double)1, max((long double)0, x / (1.5L * (long double)U)));
    long double P;
    if (L <= 60.0L) P = L;
    else P = min((long double)100, 60.0L + logl(x / a60));
    printf("k=%lld U=%lld ref=%.3Lf\n", k, U, a60);
    finish((double)P);
}
