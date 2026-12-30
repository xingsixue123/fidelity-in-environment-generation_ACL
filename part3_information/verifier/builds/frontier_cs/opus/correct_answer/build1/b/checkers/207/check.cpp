// Checker for problem 207 (sorting against Jerry's swaps, minimise V = R * sum|u-v|).
// usage: check <input> <contestant output> <reference file: "B H" (baseline value, best value)>
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long N, M;
    vector<int> S, X, Y;
    {
        TokReader in(argv[1]);
        if (!in.readInt(N, 1, 10000000)) finish(0, "bad input file");
        S.resize((size_t)N);
        for (long long i = 0; i < N; i++) { long long v; if (!in.readInt(v, 0, N - 1)) finish(0, "bad input file"); S[i] = (int)v; }
        if (!in.readInt(M, 0, 100000000)) finish(0, "bad input file");
        X.resize((size_t)M); Y.resize((size_t)M);
        for (long long j = 0; j < M; j++) {
            long long a, b;
            if (!in.readInt(a, 0, N - 1) || !in.readInt(b, 0, N - 1)) finish(0, "bad input file");
            X[j] = (int)a; Y[j] = (int)b;
        }
    }
    double Bv = -1, Hv = -1;
    if (argc >= 4) {
        TokReader rf(argv[3]);
        long long b, h;
        if (rf.ok() && rf.readInt(b, 0, 4000000000000000000LL) && rf.readInt(h, 0, 4000000000000000000LL)) { Bv = (double)b; Hv = (double)h; }
    }
    if (Bv < 0) finish(0, "checker error: missing reference values");

    TokReader out(argv[2]);
    long long R;
    if (!out.readInt(R, 0, M)) finish(0, "invalid: first token must be R with 0<=R<=M");
    long long sum = 0;
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.readInt(u, 0, N - 1) || !out.readInt(v, 0, N - 1)) {
            char b[160];
            snprintf(b, sizeof b, "invalid: expected R lines 'u v' with 0<=u,v<N (round %lld)", k);
            finish(0, b);
        }
        swap(S[X[k]], S[Y[k]]);   // Jerry's move
        swap(S[u], S[v]);         // contestant's move
        sum += llabs(u - v);
    }
    long long Vclaim;
    if (!out.readInt(Vclaim, LLONG_MIN, LLONG_MAX)) finish(0, "invalid: expected the value V on the last line");
    if (!out.atEOF()) finish(0, "invalid: extra tokens after V");
    for (long long i = 0; i < N; i++)
        if (S[i] != i) finish(0, "wrong: the array is not sorted after R rounds");
    long long V = R * sum;  // R <= 6e5, sum <= R*N <= 1.2e11: fits in int64
    if (Vclaim != V) {
        char b[200];
        snprintf(b, sizeof b, "invalid: printed V=%lld but R*sum|u-v| = %lld", Vclaim, V);
        finish(0, b);
    }
    double P;
    double Vd = (double)V;
    if (V == 0) P = 100;
    else if (Bv > Hv) {
        double Plow = 60.0 * max(0.0, (Bv - Vd) / (Bv - Hv));
        P = (Plow <= 60.0) ? Plow : min(100.0, 60.0 + log(Hv / Vd));
    } else {  // degenerate reference (B <= H): only the upper branch is meaningful
        P = (Vd <= Hv && Hv > 0) ? min(100.0, 60.0 + log(Hv / Vd)) : 0.0;
    }
    char b[200];
    snprintf(b, sizeof b, "OK R=%lld sum=%lld V=%lld (baseline B=%.0f, best H=%.0f)", R, sum, V, Bv, Hv);
    finish(P, b);
}
