// Problem 183: maximum independent set (maximize |S|).
#include "common.h"
#include <algorithm>
using namespace chk;

// Stored reference sizes (owner), used only when the reference file is missing, keyed by (N, M).
static long long fallbackR(long long N, long long M) {
    static const long long T[][3] = {{10000, 100000, 4200}, {10000, 500000, 4200}, {9892, 300000, 4154},
                                     {9892, 500000, 4154},  {3423, 379503, 3000},  {2185, 455248, 1830},
                                     {1955, 401194, 1599},  {8274, 299982, 3475},  {8363, 277982, 3512},
                                     {8363, 177982, 3512}};
    for (auto& e : T)
        if (e[0] == N && e[1] == M) return e[2];
    return -1;
}

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    TokenReader inr;
    inr.what = "input";
    if (!inr.open(argv[1])) envError("cannot open input");
    std::string t;
    long long N, M;
    if (!inr.next(t)) envError("bad input");
    N = std::atoll(t.c_str());
    if (!inr.next(t)) envError("bad input");
    M = std::atoll(t.c_str());
    if (N < 1 || M < 0) envError("bad N/M");
    std::vector<int> eu((size_t)M), ev((size_t)M);
    for (long long i = 0; i < M; i++) {
        if (!inr.next(t)) envError("input truncated");
        eu[(size_t)i] = std::atoi(t.c_str());
        if (!inr.next(t)) envError("input truncated");
        ev[(size_t)i] = std::atoi(t.c_str());
        if (eu[(size_t)i] < 1 || eu[(size_t)i] > N || ev[(size_t)i] < 1 || ev[(size_t)i] > N) envError("edge out of range");
    }

    long long R = -1;
    if (argc >= 4) {
        std::vector<std::string> ref = readAllTokens(argv[3], 1);
        long long v;
        if (!ref.empty() && parseIntStrict(ref[0], v) == 1 && v > 0) R = v;
    }
    if (R <= 0) R = fallbackR(N, M);
    if (R <= 0) envError("no reference size for this test");

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    std::vector<char> x((size_t)N + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= N; i++) {
        if (!out.next(t)) reject("output ended after " + std::to_string(i - 1) + " of " + std::to_string(N) + " values");
        if (t == "0") x[(size_t)i] = 0;
        else if (t == "1") { x[(size_t)i] = 1; K++; }
        else {
            long long v;
            if (parseIntStrict(t, v) == 0) reject("malformed integer " + shown(t) + " on line " + std::to_string(i));
            reject("value " + shown(t) + " for vertex " + std::to_string(i) + " is not 0 or 1");
        }
    }
    out.expectEnd();

    for (long long i = 0; i < M; i++)
        if (eu[(size_t)i] != ev[(size_t)i] && x[(size_t)eu[(size_t)i]] && x[(size_t)ev[(size_t)i]])
            reject("vertices " + std::to_string(eu[(size_t)i]) + " and " + std::to_string(ev[(size_t)i]) +
                   " are both selected but adjacent");

    double P = K > 0 ? logBand(60.0 * (double)K / (double)R, (double)K / (double)R) : 0.0;
    finish(P, "OK: K = " + std::to_string(K) + ", reference R = " + std::to_string(R));
}
