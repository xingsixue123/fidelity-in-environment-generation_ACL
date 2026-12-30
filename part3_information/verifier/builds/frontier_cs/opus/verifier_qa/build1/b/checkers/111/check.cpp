// Problem 111: subset of [1,n] whose pairwise XORs are all distinct (maximize its size).
#include "common.h"
#include <algorithm>
using namespace chk;

// Stored reference sizes (owner), used only when the reference file is missing, keyed by n.
static long long fallbackR(long long n) {
    static const long long T[][2] = {{4194304, 2048}, {8388608, 2048}, {5827698, 2048}, {6358178, 2048},
                                     {9847922, 2404}, {6552200, 2048}, {7113992, 2048}, {4843011, 2048},
                                     {7959139, 2048}, {9396918, 2294}};
    for (auto& e : T)
        if (e[0] == n) return e[1];
    return -1;
}

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1], 1);
    if (in.empty()) envError("cannot read n");
    long long n = std::atoll(in[0].c_str());
    if (n < 1 || n > 10000000) envError("n out of range");

    long long R = -1;
    if (argc >= 4) {
        std::vector<std::string> ref = readAllTokens(argv[3], 1);
        long long v;
        if (!ref.empty() && parseIntStrict(ref[0], v) == 1 && v > 0) R = v;
    }
    if (R <= 0) R = fallbackR(n);
    if (R <= 0) envError("no reference size for n = " + std::to_string(n));

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    long long m = readInt(out, "m");
    if (m < 0 || m > n) reject("m = " + std::to_string(m) + " outside [0, n]");
    std::vector<int> a((size_t)m);
    std::vector<char> seen((size_t)n + 1, 0);
    for (long long i = 0; i < m; i++) {
        long long v = readInt(out, "element " + std::to_string(i + 1));
        if (v < 1 || v > n) reject("element " + std::to_string(v) + " outside [1, n]");
        if (seen[(size_t)v]) reject("element " + std::to_string(v) + " repeated");
        seen[(size_t)v] = 1;
        a[(size_t)i] = (int)v;
    }
    out.expectEnd();

    // All pairwise XORs must be distinct. Values are < 2^24, so XORs are < 2^24; a repeat is
    // found after at most 2^24 + 1 pair visits (pigeonhole), so this loop is bounded.
    long long maxv = 1;
    while (maxv <= n) maxv <<= 1;
    std::vector<unsigned char> bits((size_t)(maxv / 8 + 1), 0);
    for (size_t i = 0; i < a.size(); i++)
        for (size_t j = i + 1; j < a.size(); j++) {
            unsigned long long x = (unsigned long long)(a[i] ^ a[j]);
            unsigned char& b = bits[x >> 3];
            unsigned char bit = (unsigned char)(1u << (x & 7));
            if (b & bit)
                reject("XOR value " + std::to_string(x) + " occurs twice (e.g. " + std::to_string(a[i]) + " xor " +
                       std::to_string(a[j]) + ")");
            b |= bit;
        }

    double X = (double)m;
    double P = m > 0 ? logBand(60.0 * X / (double)R, X / (double)R) : 0.0;
    finish(P, "OK: |S| = " + std::to_string(m) + ", reference R = " + std::to_string(R));
}
