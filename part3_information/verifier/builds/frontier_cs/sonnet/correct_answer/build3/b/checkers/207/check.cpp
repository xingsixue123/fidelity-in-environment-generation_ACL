// Problem 207: sorting game against Jerry.  Output: R, then R lines "u v", then V.
// V' = R * sum|u-v| is recomputed; the printed V must equal it.  The array must be sorted after R rounds.
// Reference file: "B H" (baseline and best efficiency values).  Score per the statement.
#include "common.h"

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll N, M;
    in.nextInt(N);
    vector<int> S(N);
    for (ll i = 0; i < N; i++) { ll v; in.nextInt(v); S[i] = (int)v; }
    in.nextInt(M);
    vector<int> X(M), Y(M);
    for (ll i = 0; i < M; i++) { ll a, b; in.nextInt(a); in.nextInt(b); X[i] = (int)a; Y[i] = (int)b; }
    Reader out; load_output(out, argv[2]);
    ll R;
    if (!out.nextInt(R)) fail("missing R");
    if (R < 0 || R > M) fail("R out of range");
    ll sum = 0;
    for (ll k = 0; k < R; k++) {
        ll u, v;
        if (!out.nextInt(u) || !out.nextInt(v)) fail("truncated swap list");
        if (u < 0 || u >= N || v < 0 || v >= N) fail("index out of range");
        swap(S[X[k]], S[Y[k]]);
        swap(S[u], S[v]);
        sum += llabs(u - v);
    }
    ll Vprinted;
    if (!out.nextInt(Vprinted)) fail("missing final V line");
    if (!out.atEnd()) fail("extra tokens after V");
    for (ll i = 0; i < N; i++) if (S[i] != i) fail("array not sorted after R rounds");
    ll V = R * sum;      // <= 6e5 * 6e5*2e5 = 7.2e16 fits in 64 bits
    if (Vprinted != V) fail("printed V does not match R * sum|u-v|");
    double Bv = 0, Hv = 0;
    bool haveRef = false;
    if (argc > 3) {
        string s = read_small_file(argv[3]);
        if (sscanf(s.c_str(), "%lf %lf", &Bv, &Hv) == 2 && Bv > 0) haveRef = true;
    }
    double P;
    if (V == 0) P = 100;
    else if (!haveRef) P = 60;                 // no reference available: cannot compare
    else if (Bv <= Hv) P = (V <= Hv) ? min(100.0, 60.0 + log(Hv / (double)V)) : 0.0;
    else {
        double Plow = 60.0 * max(0.0, (Bv - (double)V) / (Bv - Hv));
        P = score_min_ratio((double)V, Hv, Plow);
    }
    printf("N=%lld M=%lld R=%lld V=%lld B=%.0f H=%.0f\n", N, M, R, V, Bv, Hv);
    emit_points(P);
}
CHECKER_MAIN(run)
