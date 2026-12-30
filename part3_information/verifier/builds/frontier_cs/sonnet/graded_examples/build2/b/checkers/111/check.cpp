// Checker for 111: Distinct Pairwise XOR Set
// usage: check <input> <output> <reference>
#include "tok.h"
#include <vector>
#include <algorithm>

static int polys[13] = {0, 0x3, 0x7, 0xB, 0x13, 0x25, 0x43, 0x83, 0x11D, 0x211, 0x409, 0x805, 0x1053};
static int gfmul(int a, int b, int k) {
    int r = 0;
    while (b) {
        if (b & 1) r ^= a;
        b >>= 1;
        a <<= 1;
        if ((a >> k) & 1) a ^= polys[k];
    }
    return r;
}
// fallback reference: size of best Sidon (x, x^3) construction (xor-shifted by 1) restricted to [1,n]
static long long fallbackRef(long long n) {
    long long best = 1;
    for (int k = 1; k <= 12; k++) {
        long long c = 0;
        for (int x = 0; x < (1 << k); x++) {
            long long v = ((long long)x << k) | gfmul(gfmul(x, x, k), x, k);
            v ^= 1;
            if (v >= 1 && v <= n) c++;
        }
        best = std::max(best, c);
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 4) { printf("usage\nPOINTS 0\n"); return 0; }
    // ---- input ----
    long long n = 0;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    // ---- reference ----
    long long R = 0;
    {
        FILE* f = fopen(argv[3], "r");
        if (f) {
            long long v;
            if (fscanf(f, "%lld", &v) == 1 && v > 0) R = v;
            fclose(f);
        }
        if (R <= 0) R = fallbackRef(n);
    }
    long long need = 0;  // floor(sqrt(n/2)) = largest k with 2k^2 <= n
    while (2 * (need + 1) * (need + 1) <= n) need++;

    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[64];
    int r = t.next(b, sizeof b);
    if (r != 1) fail("missing m");
    long long m;
    if (!parseLL(b, m)) fail("m not an integer");
    if (m < 1 || m > n) fail("m out of range");
    if (m < need) fail("set smaller than floor(sqrt(n/2))");
    std::vector<int> a;
    a.reserve(m);
    for (long long i = 0; i < m; i++) {
        r = t.next(b, sizeof b);
        if (r != 1) fail("missing / malformed element");
        long long v;
        if (!parseLL(b, v)) fail("element not an integer");
        if (v < 1 || v > n) fail("element out of range");
        a.push_back((int)v);
    }
    if (!t.atEof()) fail("extra tokens after the set");
    {
        std::vector<int> s = a;
        std::sort(s.begin(), s.end());
        for (size_t i = 1; i < s.size(); i++)
            if (s[i] == s[i - 1]) fail("duplicate element");
    }
    // xor distinctness; xor values < 2^24 (n <= 1e7 < 2^24)
    int bits = 1;
    while ((1LL << bits) <= n) bits++;
    std::vector<unsigned char> seen((size_t)1 << bits, 0);
    for (long long i = 0; i < m; i++)
        for (long long j = i + 1; j < m; j++) {
            unsigned x = (unsigned)(a[i] ^ a[j]);
            if (seen[x]) fail("two pairs share the same xor");
            seen[x] = 1;
        }
    double X = (double)m, Rd = (double)R;
    double L = 60.0 * X / Rd;
    double P;
    if (L <= 60.0) P = L;
    else P = std::min(100.0, 60.0 + log(X / Rd));
    printf("m=%lld ref=%lld\n", m, R);
    emit(P);
    return 0;
}
