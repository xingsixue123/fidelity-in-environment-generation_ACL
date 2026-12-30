// Problem 183: maximum independent set; score by size vs stored reference R.
#include "common.h"
using namespace cc;

// stored reference sizes (owner supplied) keyed by (N, M) -- fallback when the ref file is missing/empty
static const struct { long long N, M, R; } TABLE[] = {
    {10000, 100000, 4200}, {10000, 500000, 4200}, {9892, 300000, 4154}, {9892, 500000, 4154},
    {3423, 379503, 3000},  {2185, 455248, 1830},  {1955, 401194, 1599}, {8274, 299982, 3475},
    {8363, 277982, 3512},  {8363, 177982, 3512},
};

static bool read_ref_int(const char* path, long long& v) {
    Reader R;
    if (!path[0] || !R.open(path)) return false;
    return rd_int(R, v) && v > 0;
}

void run(const char* inPath, const char* outPath, const char* refPath) {
    Input in(inPath);
    long long N = in.ll(), M = in.ll();
    if (N < 1 || N > 50000000 || M < 0 || M > 200000000) { printf("INTERNAL: unsupported size\n"); done(0.0); }
    std::vector<int> eu((size_t)M), ev((size_t)M);
    for (long long i = 0; i < M; i++) {
        long long u = in.ll(), v = in.ll();
        if (u < 1 || u > N || v < 1 || v > N) { printf("INTERNAL: bad edge in input\n"); done(0.0); }
        eu[i] = (int)u; ev[i] = (int)v;
    }
    long long Rref = 0;
    bool haveRef = read_ref_int(refPath, Rref);
    if (!haveRef) {
        for (auto& t : TABLE) if (t.N == N && t.M == M) Rref = t.R;
        if (Rref <= 0) {   // last resort: greedy independent set in index order
            std::vector<char> blocked((size_t)N + 1, 0);
            std::vector<std::vector<int>> adj((size_t)N + 1);
            for (long long i = 0; i < M; i++) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
            long long cnt = 0;
            for (long long v = 1; v <= N; v++) if (!blocked[v]) { cnt++; for (int w : adj[v]) blocked[w] = 1; }
            Rref = std::max<long long>(1, cnt);
            printf("NOTE: no stored reference found, using a greedy size\n");
        }
    }

    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    std::vector<char> x((size_t)N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; i++) {
        long long v;
        if (!rd_int(R, v)) invalid("missing / malformed value");
        if (v != 0 && v != 1) invalid("value is not 0/1");
        x[i] = (char)v;
        K += v;
    }
    if (!R.rest_blank()) invalid("extra content after N values");
    for (long long i = 0; i < M; i++)
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]]) invalid("two selected vertices are adjacent");
    double Kd = (double)K, Rd = (double)Rref;
    double Plow = 60.0 * Kd / Rd;
    double P = (Plow <= 60.0) ? std::max(0.0, Plow) : std::min(100.0, 60.0 + ln_(Kd / Rd));
    printf("K=%lld R=%lld\n", K, Rref);
    done(P);
}
