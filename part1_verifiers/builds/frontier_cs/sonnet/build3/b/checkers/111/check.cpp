// Problem 111: distinct pairwise XOR set. Usage: check <input> <output> <ref>
#include "common.h"

// Reference size by the algebraic construction (x, x^3) over GF(2^d), restricted to a<A:
//   R(n) = max_d min(2^d, floor((n+1)/2^d)).  Also used as fallback if the ref file is empty.
static long long refSize(long long n) {
    long long best = 0;
    for (int d = 1; d <= 30; ++d) {
        long long A = min(1LL << d, (n + 1) >> d);
        best = max(best, A);
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long n = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1) finish(0, "bad input file");
        fclose(f);
    }
    long long R = 0;
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt)) {
            long long v;
            if (parseInt(rt[0], v) && v > 0) R = v;
        }
    }
    if (R <= 0) R = refSize(n);

    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    long long m;
    if (!tk.next(t) || !parseInt(t, m)) fail("first token is not an integer m");
    if (m < 0) fail("negative m");
    long long need = 0;
    while (2 * (need + 1) * (need + 1) <= n) ++need;   // floor(sqrt(n/2))
    if (m < need) fail("m < floor(sqrt(n/2))");
    int bits = 1;
    while ((1LL << bits) <= n) ++bits;                  // all values and xors < 2^bits
    long long maxPairs = (1LL << bits) - 1;            // distinct non-zero xor values
    if (m > 1000000 || m * (m - 1) / 2 > maxPairs) fail("too many elements for distinct xors");
    if (m > (long long)ob.d.size()) fail("fewer numbers than m");
    vector<int> a;
    a.reserve(m);
    for (long long i = 0; i < m; ++i) {
        long long v;
        if (!tk.next(t)) fail("missing elements");
        if (!parseInt(t, v)) fail("non-integer element");
        if (v < 1 || v > n) fail("element out of range");
        a.push_back((int)v);
    }
    if (!tk.atEnd()) fail("extra tokens after the set");
    {
        vector<int> s = a;
        sort(s.begin(), s.end());
        for (size_t i = 1; i < s.size(); ++i) if (s[i] == s[i - 1]) fail("duplicate element");
    }
    vector<uint64_t> seen(((size_t)1 << bits) / 64 + 1, 0);
    for (long long i = 0; i < m; ++i)
        for (long long j = i + 1; j < m; ++j) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            uint64_t& w = seen[x >> 6];
            uint64_t bit = 1ULL << (x & 63);
            if (w & bit) fail("repeated xor value");
            w |= bit;
        }
    double X = (double)m;
    double L = 60.0 * X / (double)R;
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(X / (double)R));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: X=%lld R=%lld", m, R);
    finish(P, msg);
}
