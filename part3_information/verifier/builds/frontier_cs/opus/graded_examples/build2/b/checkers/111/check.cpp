// Checker for problem 111: Distinct Pairwise XOR Set.
#include "tok.h"
#include <vector>
#include <algorithm>
#include <cstdint>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n;
    if (!in.readInt(n) || n < 1) zero("bad input");

    // Reference size R (stored in the .ref file). Fallback when no ref is given:
    // R(n) = max_t min(2^t, floor(n / 2^t)) -- the size of the (x, x^3) Sidon-set construction,
    // which reproduces every reference value recovered from the owner's graded points.
    long long R = -1;
    if (argc >= 4) { Reader rf(argv[3]); long long v; if (rf.readInt(v) && v > 0) R = v; }
    if (R <= 0) {
        R = 1;
        for (int t = 0; t < 40 && (1LL << t) <= n; t++) R = std::max(R, std::min(1LL << t, n >> t));
    }

    Reader out(argv[2]);
    long long m;
    if (!out.readInt(m)) zero("cannot read m");
    if (m < 0 || m > n) zero("m out of range");
    long long need = 0;
    while (2 * (need + 1) * (need + 1) <= n) need++;   // floor(sqrt(n/2))
    if (m < need) {
        char b[160]; std::snprintf(b, sizeof b, "m=%lld < floor(sqrt(n/2))=%lld", m, need); zero(b);
    }
    // m*(m-1)/2 distinct nonzero XORs of values < 2^24 need m*(m-1)/2 <= 2^24-1
    int bits = 1; while ((1LL << bits) <= n) bits++;
    long long maxx = (1LL << bits) - 1;
    bool impossible = (m * (m - 1) / 2 > maxx);
    std::vector<uint32_t> a;
    a.reserve(impossible ? 0 : m);
    std::vector<uint8_t> used(n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v;
        if (!out.readInt(v)) zero("cannot read element");
        if (v < 1 || v > n) zero("element out of range");
        if (used[v]) zero("duplicate element");
        used[v] = 1;
        if (!impossible) a.push_back((uint32_t)v);
    }
    if (!out.atEof()) zero("extra data after the set");
    if (impossible) zero("too many elements: XORs cannot be distinct");
    std::vector<uint64_t> seen((maxx >> 6) + 1, 0);
    for (size_t i = 0; i < a.size(); i++)
        for (size_t j = 0; j < i; j++) {
            uint32_t x = a[i] ^ a[j];
            uint64_t &w = seen[x >> 6];
            uint64_t bit = 1ULL << (x & 63);
            if (w & bit) zero("two pairs have equal XOR");
            w |= bit;
        }
    double X = (double)m, A = (double)R;
    double L = 60.0 * X / A, P;
    if (L <= 60) P = L; else P = std::min(100.0, 60.0 + std::log(X / A));
    char b[200]; std::snprintf(b, sizeof b, "valid: |S|=%lld reference=%lld", m, R);
    finish(P, b);
}
