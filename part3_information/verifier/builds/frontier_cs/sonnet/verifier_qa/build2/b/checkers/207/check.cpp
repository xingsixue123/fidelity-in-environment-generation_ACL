// Problem 207: sorting game against Jerry; V = R * sum|u-v|, printed V must be exact.
#include "common.h"
using namespace cc;

void run(const char* inPath, const char* outPath, const char*) {
    Input in(inPath);
    long long N = in.ll();
    std::vector<int> S((size_t)N);
    for (auto& v : S) {
        long long a = in.ll();
        if (a < 0 || a >= N) { printf("INTERNAL: bad permutation in input\n"); done(0.0); }
        v = (int)a;
    }
    long long M = in.ll();
    std::vector<int> jx((size_t)M), jy((size_t)M);
    for (long long i = 0; i < M; i++) {
        long long a = in.ll(), b = in.ll();
        if (a < 0 || a >= N || b < 0 || b >= N) { printf("INTERNAL: bad Jerry swap in input\n"); done(0.0); }
        jx[i] = (int)a; jy[i] = (int)b;
    }

    const double B = 3.3e15, H = 1e13;
    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    long long Rr;
    if (!rd_int(R, Rr)) invalid("bad first token (R)");
    if (Rr < 0 || Rr > M) invalid("R out of [0,M]");
    long long sum = 0;
    for (long long k = 0; k < Rr; k++) {
        long long u, v;
        if (!rd_int(R, u) || !rd_int(R, v)) invalid("missing / malformed swap");
        if (u < 0 || u >= N || v < 0 || v >= N) invalid("swap index out of range");
        std::swap(S[jx[k]], S[jy[k]]);
        std::swap(S[u], S[v]);
        sum += (u > v) ? (u - v) : (v - u);
    }
    long long Vclaim;
    if (!rd_int(R, Vclaim)) invalid("missing / malformed V");
    if (!R.rest_blank()) invalid("extra content after V");
    for (long long i = 0; i < N; i++)
        if (S[i] != i) invalid("array not sorted after R rounds");
    __int128 Vt = (__int128)Rr * sum;
    if ((__int128)Vclaim != Vt) invalid("printed V differs from R * sum|u-v|");
    long long V = (long long)Vt;
    printf("R=%lld sum=%lld V=%lld\n", Rr, sum, V);
    double P;
    if (V == 0) P = 100.0;
    else {
        double Vd = (double)V;
        double Plow = 60.0 * std::max(0.0, (B - Vd) / (B - H));
        P = (Plow <= 60.0) ? Plow : std::min(100.0, 60.0 + ln_(H / Vd));
    }
    done(P);
}
