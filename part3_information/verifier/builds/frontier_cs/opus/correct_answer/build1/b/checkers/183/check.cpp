// Checker for problem 183 (maximum independent set, 0/1 indicator per vertex).
// usage: check <input> <contestant output> <reference file: R = reference independent-set size>
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long N, M;
    vector<int> eu, ev;
    {
        TokReader in(argv[1]);
        if (!in.readInt(N, 1, 10000000) || !in.readInt(M, 0, 100000000)) finish(0, "bad input file");
        eu.resize((size_t)M); ev.resize((size_t)M);
        for (long long i = 0; i < M; i++) {
            long long u, v;
            if (!in.readInt(u, 1, N) || !in.readInt(v, 1, N)) finish(0, "bad input file");
            eu[i] = (int)u; ev[i] = (int)v;
        }
    }
    long long R = -1;
    if (argc >= 4) {
        TokReader rf(argv[3]);
        long long r;
        if (rf.ok() && rf.readInt(r, 1, 1000000000)) R = r;
    }
    if (R <= 0) finish(0, "checker error: missing reference value");

    TokReader out(argv[2]);
    vector<unsigned char> x((size_t)N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; i++) {
        long long v;
        if (!out.readInt(v, 0, 1)) finish(0, "invalid: expected exactly N values, each 0 or 1");
        x[i] = (unsigned char)v;
        K += v;
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the N values");
    for (long long i = 0; i < M; i++)
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]]) {
            char b[160];
            snprintf(b, sizeof b, "invalid: adjacent vertices %d and %d both selected", eu[i], ev[i]);
            finish(0, b);
        }
    double Kd = (double)K, Rd = (double)R;
    double Plow = 60.0 * Kd / Rd;
    double P = (Plow <= 60.0) ? max(0.0, Plow) : min(100.0, 60.0 + log(Kd / Rd));
    char b[160];
    snprintf(b, sizeof b, "OK K=%lld R=%lld", K, R);
    finish(P, b);
}
