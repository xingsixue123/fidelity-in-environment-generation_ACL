// Checker for problem 27 (rectangle-free point set in an n x m grid).
// usage: check <input> <contestant output> [reference (unused)]
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

static long long isqrtll(long long v) {
    long long r = (long long)std::sqrt((double)v);
    while (r > 0 && r * r > v) r--;
    while ((r + 1) * (r + 1) <= v) r++;
    return r;
}

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n, m;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 100000) || !in.readInt(m, 1, 100000) || n * m > 100000) finish(0, "bad input file");
    }
    long long cells = n * m;
    TokReader out(argv[2]);
    long long k;
    if (!out.readInt(k, 0, cells)) finish(0, "invalid: first token must be an integer k with 0<=k<=n*m");
    vector<unsigned char> occ((size_t)cells, 0);
    vector<int> pr((size_t)k), pc((size_t)k);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.readInt(r, 1, n) || !out.readInt(c, 1, m)) finish(0, "invalid: expected k pairs r c with 1<=r<=n, 1<=c<=m");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (occ[id]) finish(0, "invalid: repeated point");
        occ[id] = 1;
        pr[i] = (int)r - 1;
        pc[i] = (int)c - 1;
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the k points");

    // Rectangle test: pick the short dimension s (rows or columns). For every line of the long
    // dimension, enumerate pairs of its points' short coordinates; a rectangle exists iff some pair
    // is seen twice. At most s*(s-1)/2+1 pairs are enumerated before a repeat is found.
    bool rowsShort = (n <= m);
    long long s = rowsShort ? n : m, longDim = rowsShort ? m : n;
    vector<vector<int>> lines((size_t)longDim);
    for (long long i = 0; i < k; i++) {
        if (rowsShort) lines[pc[i]].push_back(pr[i]);
        else lines[pr[i]].push_back(pc[i]);
    }
    vector<unsigned char> pairSeen((size_t)(s * s), 0);
    for (auto &ln : lines) {
        for (size_t i = 0; i < ln.size(); i++)
            for (size_t j = i + 1; j < ln.size(); j++) {
                int a = ln[i], b = ln[j];
                if (a > b) swap(a, b);
                size_t id = (size_t)a * (size_t)s + (size_t)b;
                if (pairSeen[id]) finish(0, "invalid: four points form an axis-parallel rectangle");
                pairSeen[id] = 1;
            }
    }
    long long U1 = m + isqrtll(n * n * m);  // floor(n*sqrt(m)+m)
    long long U2 = n + isqrtll(m * m * n);  // floor(m*sqrt(n)+n)
    long long U = min(min(U1, U2), n * m);
    double x = (double)k, a = 0.9 * (double)U;
    double L = 100.0 * min(1.0, max(0.0, x / (1.5 * (double)U)));
    double P = (L <= 60.0) ? L : min(100.0, 60.0 + log(x / a));
    char b[200];
    snprintf(b, sizeof b, "OK k=%lld U=%lld a=%.1f", k, U, a);
    finish(P, b);
}
