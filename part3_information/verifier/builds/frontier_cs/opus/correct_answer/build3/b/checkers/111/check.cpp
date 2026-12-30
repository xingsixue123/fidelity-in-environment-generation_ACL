// Checker for problem 111 (distinct pairwise XOR set).
// Usage: check <input> <contestant output> <reference>
// Reference file: "R <size of a validated reference set>" (other lines ignored).
#include "cklib.h"
#include <vector>
#include <cstdint>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n");
    if (n < 1 || n > 100000000) judgeError("bad n");

    long long R = 0;
    {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "R", v)) {
            if (!parseInt(v, 1, n, R)) judgeError("bad R in reference file");
        } else judgeError("reference file missing R");
    }

    // floor(sqrt(n/2)) = largest k with 2*k*k <= n
    long long need = (long long)std::sqrt((double)n / 2.0);
    while (need > 0 && 2 * need * need > n) --need;
    while (2 * (need + 1) * (need + 1) <= n) ++need;

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    long long m = needInt(out, 0, n, "m");
    std::vector<uint64_t> used((n >> 6) + 2, 0);
    std::vector<int> S;
    S.reserve((size_t)std::min<long long>(m, 1 << 20));
    for (long long i = 0; i < m; ++i) {
        long long a = needInt(out, 1, n, "element of S (must be in [1,n])");
        if ((used[a >> 6] >> (a & 63)) & 1ULL) reject("duplicate element " + std::to_string(a));
        used[a >> 6] |= 1ULL << (a & 63);
        S.push_back((int)a);
    }
    needEOF(out);
    if (m < need)
        reject("|S| = " + std::to_string(m) + " < floor(sqrt(n/2)) = " + std::to_string(need));

    // Pairwise XOR distinctness. All XORs are < 2^b where 2^b > n.
    int b = 0;
    while ((1LL << b) <= n) ++b;
    long long space = 1LL << b;
    // Pigeonhole: more pairs than nonzero values => impossible.
    if ((long double)m * (m - 1) / 2 > (long double)(space - 1))
        reject("too many elements: pairwise XORs cannot all be distinct");
    std::vector<uint64_t> seen((space >> 6) + 1, 0);
    for (size_t i = 0; i < S.size(); ++i)
        for (size_t j = i + 1; j < S.size(); ++j) {
            uint32_t v = (uint32_t)(S[i] ^ S[j]);
            uint64_t bit = 1ULL << (v & 63);
            if (seen[v >> 6] & bit)
                reject("XOR value " + std::to_string(v) + " produced by two different pairs");
            seen[v >> 6] |= bit;
        }

    double X = (double)m;
    double L = 60.0 * X / (double)R;
    double P = (L <= 60.0) ? L : upperBand(X / (double)R);
    finish(P, "OK X=" + std::to_string(m) + " R=" + std::to_string(R) + " required=" + std::to_string(need));
}
