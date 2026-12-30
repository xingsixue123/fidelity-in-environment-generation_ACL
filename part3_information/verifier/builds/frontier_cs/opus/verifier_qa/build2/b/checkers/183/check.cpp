// Checker for problem 183: maximum independent set.
#include "checklib.h"

using namespace chk;

// Stored reference sizes keyed by (N, M) (fallback when the reference file is unavailable).
static long long storedR(long long N, long long M) {
    static const long long T[][3] = {{10000, 100000, 4200}, {10000, 500000, 4200}, {9892, 300000, 4154},
                                     {9892, 500000, 4154},  {3423, 379503, 3000},  {2185, 455248, 1830},
                                     {1955, 401194, 1599},  {8274, 299982, 3475},  {8363, 277982, 3512},
                                     {8363, 177982, 3512}};
    for (auto &t : T)
        if (t[0] == N && t[1] == M) return t[2];
    return -1;
}

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long N, M;
    if (!in.readLooseInt(N) || !in.readLooseInt(M) || N < 1 || N > 10000000 || M < 0)
        finish(0.0, "bad test input");
    std::vector<int> eu, ev;
    eu.reserve(M);
    ev.reserve(M);
    for (long long i = 0; i < M; ++i) {
        long long u, v;
        if (!in.readLooseInt(u) || !in.readLooseInt(v) || u < 1 || u > N || v < 1 || v > N)
            finish(0.0, "bad test input (edge list)");
        eu.push_back((int)u);
        ev.push_back((int)v);
    }

    long long R = -1;
    {
        std::string ref = slurp(argc > 3 ? argv[3] : nullptr), v;
        if (refValue(ref, "R", v)) R = std::atoll(v.c_str());
        if (R <= 0) R = storedR(N, M);
        if (R <= 0) finish(0.0, "no reference size known for this test (checker misconfigured)");
    }

    Reader out(argv[2]);
    checkOutputFile(out);
    std::vector<unsigned char> x(N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; ++i) {
        long long v;
        if (out.readInt(v, 0, 1) != TOK_OK) reject(fmt("line %lld: expected 0 or 1", i));
        x[i] = (unsigned char)v;
        K += v;
    }
    if (!out.atEOF()) reject("extra content after the N values");

    for (long long i = 0; i < M; ++i)
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]])
            reject(fmt("vertices %d and %d are both selected but adjacent", eu[i], ev[i]));

    double P = bandScore(60.0 * (double)K / (double)R, (double)K / (double)R);
    finish(P, fmt("OK: K=%lld R=%lld", K, R));
}
