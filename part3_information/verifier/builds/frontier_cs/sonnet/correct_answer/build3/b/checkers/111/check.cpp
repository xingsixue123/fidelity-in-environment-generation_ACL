// Problem 111: subset of {1..n} with pairwise-distinct XORs; size >= floor(sqrt(n/2)) required; maximise size.
// Reference R = size of the validated reference set (ref file: first token = R).  If no ref file is given,
// R is recomputed here from the same algebraic construction {(x<<p) | (x^3 xor 1)} over GF(2^p).
#include "common.h"

static int polyOf(int p) { static int P[13] = {0,0,0x7,0xB,0x13,0x25,0x43,0x83,0x11B,0x211,0x409,0x805,0x1053}; return P[p]; }
static unsigned gmul(unsigned a, unsigned b, int p) {
    unsigned poly = polyOf(p), r = 0;
    while (b) { if (b & 1) r ^= a; b >>= 1; a <<= 1; if ((a >> p) & 1) a ^= poly; }
    return r;
}
static ll algebraic_reference(ll n) {
    ll best = 0;
    for (int p = 2; p <= 12; p++) {
        ll cnt = 0;
        for (unsigned x = 0; x < (1u << p); x++) {
            unsigned c = gmul(gmul(x, x, p), x, p) ^ 1u;
            ull e = ((ull)x << p) | c;
            if (e >= 1 && e <= (ull)n) cnt++;
        }
        best = max(best, cnt);
    }
    return best;
}

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n; in.nextInt(n);
    ll thr = 0; while (2 * (thr + 1) * (thr + 1) <= n) thr++;     // floor(sqrt(n/2))
    ll R = 0;
    if (argc > 3) {
        string s = read_small_file(argv[3]);
        R = atoll(s.c_str());
    }
    if (R <= 0) R = max(1LL, max(thr, algebraic_reference(n)));

    Reader out; load_output(out, argv[2]);
    ll m;
    if (!out.nextInt(m)) fail("missing m");
    if (m < 0) fail("negative m");
    if (m < thr) fail("size below floor(sqrt(n/2))");
    int bits = 1; while ((1LL << bits) <= n) bits++;
    vector<ull> seen(((size_t)1 << bits) / 64 + 1, 0);
    vector<unsigned> a; a.reserve((size_t)min<ll>(m, 1 << 20));
    for (ll i = 0; i < m; i++) {
        ll v;
        if (!out.nextInt(v)) fail("fewer than m elements");
        if (v < 1 || v > n) fail("element out of range");
        unsigned u = (unsigned)v;
        for (size_t j = 0; j < a.size(); j++) {
            unsigned x = u ^ a[j];
            if (x == 0) fail("repeated element");
            ull& w = seen[x >> 6]; ull bit = 1ULL << (x & 63);
            if (w & bit) fail("two pairs share the same XOR");
            w |= bit;
        }
        a.push_back(u);
    }
    if (!out.atEnd()) fail("extra tokens after the m elements");
    double P = score_max_ratio((double)m, (double)R);
    printf("n=%lld m=%lld thr=%lld R=%lld\n", n, m, thr, R);
    emit_points(P);
}
CHECKER_MAIN(run)
