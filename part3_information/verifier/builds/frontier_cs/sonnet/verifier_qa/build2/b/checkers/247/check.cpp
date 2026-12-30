// Problem 247: transform A into B with operations (i,j): A_i <- A_j - 1, A_j <- A_i + 1  (i<j).
#include "common.h"
using namespace cc;

// stored m_std per test (owner supplied), -1 = impossible instance; keyed by a hash of the input tokens.
// Only used when the ref file is missing/empty.
static const struct { unsigned long long h; long long m; } TABLE[] = {
    {6400178697436653555ULL, 649},
    {6863063106526421517ULL, 913},
    {10250722454744547423ULL, 1074},
    {15523609277338153041ULL, 1255},
    {17328592963260521963ULL, 1228},
    {13991254184981457775ULL, 1105},
    {2022179569961210177ULL, 805},
    {10349173827492615553ULL, 1024},
    {8984771859479520567ULL, 1104},
    {13431043682683899457ULL, 982},
    {6515270557824162667ULL, -1},
    {6232487871017497412ULL, -1},
    {4090589988354795359ULL, -1},
    {3285256362294203278ULL, -1},
    {3221316207596184864ULL, -1},
    {10980243055027729351ULL, 147},
    {9741262423597500925ULL, 503},
    {14794764863745987247ULL, 18},
    {11303393266587568690ULL, 43},
    {3903527601089070648ULL, 2944}
};

static bool read_ref(const char* path, long long& v) {
    Reader R;
    if (!path[0] || !R.open(path)) return false;
    char tok[TOKCAP];
    if (R.next(tok, TOKCAP) != 1) return false;
    if (strcasecmp(tok, "No") == 0 || strcasecmp(tok, "impossible") == 0) { v = -1; return true; }
    if (!parse_int(tok, v)) return false;
    return v >= -1;
}

static bool is_word(const char* tok, const char* w) { return strcasecmp(tok, w) == 0; }

void run(const char* inPath, const char* outPath, const char* refPath) {
    Input in(inPath);
    unsigned long long hash = 0;
    long long N = in.ll();
    hash = hash * 1000003ULL + (unsigned long long)(N + 7);
    if (N < 2 || N > 1000000) { printf("INTERNAL: bad N\n"); done(0.0); }
    std::vector<long long> A((size_t)N + 1), B((size_t)N + 1);
    for (long long i = 1; i <= N; i++) { A[i] = in.ll(); hash = hash * 1000003ULL + (unsigned long long)(A[i] + 7); }
    for (long long i = 1; i <= N; i++) { B[i] = in.ll(); hash = hash * 1000003ULL + (unsigned long long)(B[i] + 7); }

    long long ms = 0;
    bool have = read_ref(refPath, ms);
    if (!have) {
        for (auto& t : TABLE) if (t.h == hash) { ms = t.m; have = true; }
        if (!have) { printf("INTERNAL: no stored reference for this test\n"); done(0.0); }
    }
    bool possible = (ms >= 0);

    Reader R;
    if (!R.open(outPath)) invalid("cannot open output");
    char tok[TOKCAP];
    if (R.next(tok, TOKCAP) != 1) invalid("missing first token");
    if (is_word(tok, "No")) {
        if (!R.rest_blank()) invalid("extra content after No");
        if (possible) done(0.0, "answered No but the goal is achievable");
        done(100.0, "correct No");
    }
    if (!is_word(tok, "Yes")) invalid("first token is neither Yes nor No");
    if (!possible) done(0.0, "answered Yes on an impossible instance");

    long long M;
    if (!rd_int(R, M)) invalid("bad operation count");
    if (M < 0) invalid("negative operation count");
    // score is 0 for m >= 2*m_std (valid or not) and for any positive count when m_std == 0
    if (ms > 0 && M >= 2 * ms) done(0.0, "too many operations (score would be 0 anyway)");
    if (ms == 0 && M > 0) done(0.0, "m_std = 0 but operations were used");
    for (long long k = 0; k < M; k++) {
        long long i, j;
        if (!rd_int(R, i) || !rd_int(R, j)) invalid("missing / malformed operation");
        if (i < 1 || j > N || i >= j) invalid("operation needs 1 <= i < j <= N");
        long long ai = A[i], aj = A[j];
        A[i] = aj - 1;
        A[j] = ai + 1;
    }
    if (!R.rest_blank()) invalid("extra content after the operations");
    for (long long i = 1; i <= N; i++)
        if (A[i] != B[i]) invalid("final sequence differs from B");
    printf("m=%lld m_std=%lld\n", M, ms);
    if (M == 0) done(100.0);
    double m = (double)M, s = (double)ms;
    double Plow = 60.0 * std::max(0.0, (2.0 * s - m) / s);
    double P = (Plow <= 60.0) ? Plow : std::min(100.0, 60.0 + ln_(s / m));
    done(P);
}
