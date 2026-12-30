// Problem 27: rectangle-free point set in an n x m grid.
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n, m;
    if (!in.load(argv[1]) || !in.ll(n) || !in.ll(m) || n < 1 || m < 1 || n * m > 100000) finish(0, "bad input file");
    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");

    long long k;
    if (!out.nextInt(k)) invalid("bad k");
    if (k < 0 || k > n * m) invalid("k out of range");
    vector<char> used((size_t)(n * m), 0);
    // lines along the longer dimension, coordinate along the shorter one
    bool rowsShort = (n <= m);
    long long S = rowsShort ? n : m;           // size of the short dimension
    long long T = rowsShort ? m : n;           // number of lines
    vector<vector<int>> line((size_t)T);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.nextInt(r) || !out.nextInt(c)) invalid("missing/malformed point");
        if (r < 1 || r > n || c < 1 || c > m) invalid("point out of range");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) invalid("duplicate point");
        used[id] = 1;
        if (rowsShort) line[(size_t)(c - 1)].push_back((int)(r - 1));
        else line[(size_t)(r - 1)].push_back((int)(c - 1));
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after the last point");

    // rectangle <=> two lines sharing two short-dimension coordinates, i.e. a repeated pair
    vector<char> seen((size_t)(S * S), 0);
    for (long long t = 0; t < T; t++) {
        auto& v = line[(size_t)t];
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                int p = v[a], q = v[b];
                if (p > q) swap(p, q);
                size_t id = (size_t)p * (size_t)S + (size_t)q;
                if (seen[id]) invalid("axis-parallel rectangle found");
                seen[id] = 1;
            }
    }

    double U = floor(min(min((double)n * sqrt((double)m) + (double)m, (double)m * sqrt((double)n) + (double)n), (double)n * (double)m));
    if (!(U > 0)) finish(0, "internal: U<=0");
    double a = 0.9 * U;
    double x = (double)k;
    double L = 100.0 * min(1.0, max(0.0, x / (1.5 * U)));
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(x / a));
    char msg[200];
    snprintf(msg, sizeof msg, "valid k=%lld U=%.0f", k, U);
    finish(P, msg);
}
