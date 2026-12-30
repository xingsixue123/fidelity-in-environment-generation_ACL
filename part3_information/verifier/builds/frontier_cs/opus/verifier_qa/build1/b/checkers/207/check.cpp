// Problem 207: sort a permutation while Jerry swaps first each round (minimize V = R * sum|u-v|).
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    TokenReader inr;
    inr.what = "input";
    if (!inr.open(argv[1])) envError("cannot open input");
    std::string t;
    auto rd = [&]() -> long long {
        if (!inr.next(t)) envError("input truncated");
        return std::atoll(t.c_str());
    };
    long long N = rd();
    if (N < 1 || N > 10000000) envError("bad N");
    std::vector<int> S((size_t)N);
    for (long long i = 0; i < N; i++) S[(size_t)i] = (int)rd();
    long long M = rd();
    if (M < 0) envError("bad M");
    std::vector<int> JX((size_t)M), JY((size_t)M);
    for (long long j = 0; j < M; j++) {
        JX[(size_t)j] = (int)rd();
        JY[(size_t)j] = (int)rd();
        if (JX[(size_t)j] < 0 || JX[(size_t)j] >= N || JY[(size_t)j] < 0 || JY[(size_t)j] >= N) envError("bad Jerry swap");
    }

    // Baseline B and target H (= best_value, the 60-point reference). Owner: B = 3.3e15 and
    // H = 1e13 on every test. The reference file may override them as "B H".
    double Bv = 3.3e15, Hv = 1e13;
    if (argc >= 4) {
        std::vector<std::string> ref = readAllTokens(argv[3], 2);
        double b, h;
        if (ref.size() == 2 && parseRealStrict(ref[0], b) && parseRealStrict(ref[1], h) && b > h && h > 0) {
            Bv = b;
            Hv = h;
        }
    }

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    long long R = readInt(out, "R");
    if (R < 0 || R > M) reject("R = " + std::to_string(R) + " outside [0, M]");
    long long dist = 0;  // <= R * (N-1) <= 1.2e11
    for (long long k = 0; k < R; k++) {
        long long u = readInt(out, "u_" + std::to_string(k));
        long long v = readInt(out, "v_" + std::to_string(k));
        if (u < 0 || u >= N || v < 0 || v >= N)
            reject("round " + std::to_string(k) + ": index outside [0, N)");
        std::swap(S[(size_t)JX[(size_t)k]], S[(size_t)JY[(size_t)k]]);
        std::swap(S[(size_t)u], S[(size_t)v]);
        dist += u > v ? u - v : v - u;
    }
    long long Vclaim = readInt(out, "V");
    out.expectEnd();

    for (long long i = 0; i < N; i++)
        if (S[(size_t)i] != i) reject("array not sorted after " + std::to_string(R) + " rounds (position " + std::to_string(i) + ")");
    // R <= 6e5 and dist <= 1.2e11 in the official limits; guard the product anyway.
    if (R != 0 && dist > INT64_MAX / R) reject("V overflows");
    long long V = R * dist;
    if (Vclaim != V) reject("printed V = " + std::to_string(Vclaim) + " but R * sum|u-v| = " + std::to_string(V));

    double P;
    if (V == 0) P = 100.0;
    else {
        double Vd = (double)V;
        double L = 60.0 * std::max(0.0, (Bv - Vd) / (Bv - Hv));
        P = logBand(L, Hv / Vd);
    }
    finish(P, "OK: R = " + std::to_string(R) + ", V = " + std::to_string(V) + ", B = " + fmt(Bv) + ", H = " + fmt(Hv));
}
