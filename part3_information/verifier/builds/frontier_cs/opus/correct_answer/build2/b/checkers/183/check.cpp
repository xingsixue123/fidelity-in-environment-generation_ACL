// Checker for problem 183: maximum independent set.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char* refP) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long N = needInt(in, "N"), M = needInt(in, "M");
    if (N < 1 || N > 10000000 || M < 0) finish(0, "bad input");
    std::vector<int> eu((size_t)M), ev((size_t)M);
    for (long long i = 0; i < M; ++i) {
        long long u = needInt(in, "u"), v = needInt(in, "v");
        if (u < 1 || u > N || v < 1 || v > N) finish(0, "bad input edge");
        eu[i] = (int)u; ev[i] = (int)v;
    }

    Reader ref(refP);
    long long R = 0;
    { std::string t; if (ref.ok() && ref.next(t) == 1) parseInt(t, R); }
    if (R <= 0) finish(0, "missing reference value");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    std::vector<unsigned char> x((size_t)N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; ++i) {
        long long v = needInt(out, "x_i");
        if (v != 0 && v != 1) reject("x_i must be 0 or 1");
        x[i] = (unsigned char)v;
        K += v;
    }
    needEnd(out);
    for (long long i = 0; i < M; ++i)
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]])
            reject("edge " + std::to_string(eu[i]) + "-" + std::to_string(ev[i]) + " has both endpoints selected");

    double L = 60.0 * (double)K / (double)R;
    double P = bandScore(L, (double)K / (double)R);
    char msg[200];
    std::snprintf(msg, sizeof msg, "OK K=%lld R=%lld lowband=%.6f", K, R, L);
    finish(P, msg);
}
CHECKER_MAIN(run)
