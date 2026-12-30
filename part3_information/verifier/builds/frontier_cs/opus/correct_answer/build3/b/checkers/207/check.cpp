// Checker for problem 207 (sorting against Jerry's swaps, minimise V = R * sum|u-v|).
// Usage: check <input> <contestant output> <reference>
// Reference file: "B <baseline V>" and "H <best_value V>" (one per line).
#include "cklib.h"
#include <vector>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long N = inInt(in, "N");
    if (N < 1 || N > 10000000) judgeError("bad N");
    std::vector<int> S(N);
    for (long long i = 0; i < N; ++i) {
        long long v = inInt(in, "S_i");
        if (v < 0 || v >= N) judgeError("bad S_i");
        S[i] = (int)v;
    }
    long long M = inInt(in, "M");
    if (M < 0 || M > 100000000) judgeError("bad M");
    std::vector<int> X(M), Y(M);
    for (long long j = 0; j < M; ++j) {
        long long x = inInt(in, "X_j"), y = inInt(in, "Y_j");
        if (x < 0 || x >= N || y < 0 || y >= N) judgeError("bad Jerry swap");
        X[j] = (int)x; Y[j] = (int)y;
    }
    long long Bv = -1, Hv = -1;
    {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "B", v) && parseInt(v, 0, LLONG_MAX / 2, Bv) &&
            refLookup(argv[3], "H", v) && parseInt(v, 0, LLONG_MAX / 2, Hv)) {
        } else judgeError("reference file must contain B and H");
    }

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    long long R = needInt(out, 0, M, "R (must satisfy 0 <= R <= M)");
    long long sum = 0;
    for (long long k = 0; k < R; ++k) {
        long long u = needInt(out, 0, N - 1, "u_k");
        long long v = needInt(out, 0, N - 1, "v_k");
        std::swap(S[X[k]], S[Y[k]]);      // Jerry's move
        std::swap(S[u], S[v]);            // contestant's move
        sum += (u > v ? u - v : v - u);
    }
    long long claimed = needInt(out, 0, LLONG_MAX / 2, "V (last line)");
    needEOF(out);
    for (long long i = 0; i < N; ++i)
        if (S[i] != i) reject("array is not sorted after R rounds (first wrong index " + std::to_string(i) + ")");
    // R <= M <= 1e8 and sum <= R*N, so R*sum fits easily for the official limits; guard anyway.
    long double Vld = (long double)R * (long double)sum;
    if (Vld > 9.0e18L) reject("V overflows");
    long long V = R * sum;
    if (claimed != V)
        reject("printed V = " + std::to_string(claimed) + " but R * sum|u-v| = " + std::to_string(V));

    double P;
    if (V == 0) P = 100.0;
    else if (Bv > Hv) {
        double plow = 60.0 * std::max(0.0, (double)(Bv - V) / (double)(Bv - Hv));
        if (plow <= 60.0) P = plow;
        else P = (Hv > 0) ? upperBand((double)Hv / (double)V) : 60.0;
    } else {
        // degenerate reference (B <= H): 60 at the reference, log band above it, 0 below
        if (V > Hv) P = 0.0;
        else P = (Hv > 0) ? upperBand((double)Hv / (double)V) : 60.0;
    }
    finish(P, "OK R=" + std::to_string(R) + " sum=" + std::to_string(sum) + " V=" + std::to_string(V) +
              " B=" + std::to_string(Bv) + " H=" + std::to_string(Hv));
}
