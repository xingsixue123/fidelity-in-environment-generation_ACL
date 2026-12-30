// Checker for problem 111 (Distinct Pairwise XOR Set).
// usage: check <input> <contestant output> <reference file>
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long n;
    {
        TokReader in(argv[1]);
        if (!in.readInt(n, 1, 100000000)) finish(0, "bad input file");
    }
    long long need = (long long)std::sqrt((double)(n / 2));
    while (need * need > n / 2) need--;
    while ((need + 1) * (need + 1) <= n / 2) need++;   // need = floor(sqrt(n/2)) = isqrt(floor(n/2))
    long long R = need;
    if (argc >= 4) {
        TokReader rf(argv[3]);
        long long r;
        if (rf.ok() && rf.readInt(r, 1, 100000000)) R = r;
    }
    if (R <= 0) R = 1;

    TokReader out(argv[2]);
    long long m;
    if (!out.readInt(m, 0, n)) finish(0, "invalid: first token must be an integer m with 0<=m<=n");
    int bits = 0;
    while ((1LL << bits) <= n) bits++;              // every element < 2^bits, so every XOR < 2^bits
    long long maxPairs = (1LL << bits) - 1;          // distinct nonzero XOR values available
    if (m * (m - 1) / 2 > maxPairs) finish(0, "invalid: m too large for pairwise-distinct XORs (pigeonhole)");
    vector<int> a((size_t)m);
    vector<unsigned char> used((size_t)n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!out.readInt(v, 1, n)) finish(0, "invalid: expected m integers in [1,n]");
        if (used[v]) finish(0, "invalid: repeated element");
        used[v] = 1;
        a[i] = (int)v;
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the set");
    if (m < need) {
        char b[160];
        snprintf(b, sizeof b, "invalid: |S|=%lld < floor(sqrt(n/2))=%lld", m, need);
        finish(0, b);
    }
    vector<uint64_t> seen(((size_t)1 << bits) / 64 + 1, 0);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            uint64_t bit = 1ULL << (x & 63);
            if (seen[x >> 6] & bit) {
                char b[200];
                snprintf(b, sizeof b, "invalid: XOR value %u repeated (pair %d,%d)", x, a[i], a[j]);
                finish(0, b);
            }
            seen[x >> 6] |= bit;
        }
    double X = (double)m, Rd = (double)R;
    double L = 60.0 * X / Rd;
    double P = (L <= 60.0) ? L : min(100.0, 60.0 + log(X / Rd));
    char b[200];
    snprintf(b, sizeof b, "OK size=%lld reference=%lld required=%lld", m, R, need);
    finish(P, b);
}
