// Checker for problem 207 "Efficient Sorting".
// Usage: check <input> <contestant output> <reference file>
// Reference file: first two tokens are integers B (baseline V) and H (best_value).
#include "tok.h"
#include <vector>
#include <cmath>

using namespace chk;

int main(int argc, char** argv) {
    if (argc < 4) invalid("usage: check <input> <output> <ref>");

    // ---------- input ----------
    Reader in;
    if (!in.open(argv[1])) invalid("cannot open input");
    long long N, M;
    if (!in.readInt(N, 1, 10000000)) invalid("bad input: N");
    std::vector<int> S(N);
    for (long long i = 0; i < N; i++) {
        long long v;
        if (!in.readInt(v, 0, N - 1)) invalid("bad input: S");
        S[i] = (int)v;
    }
    if (!in.readInt(M, 0, 100000000)) invalid("bad input: M");
    std::vector<int> JX(M), JY(M);
    for (long long j = 0; j < M; j++) {
        long long x, y;
        if (!in.readInt(x, 0, N - 1) || !in.readInt(y, 0, N - 1)) invalid("bad input: Jerry swaps");
        JX[j] = (int)x; JY[j] = (int)y;
    }

    // ---------- contestant output ----------
    Reader out;
    if (!out.open(argv[2])) invalid("cannot open output");
    long long R;
    if (!out.readInt(R, 0, M)) invalid("R missing, malformed or outside [0, M]");
    // Simulate on the fly.
    long long sumd = 0;
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.readInt(u, 0, N - 1)) invalid("swap index u missing/malformed/out of range");
        if (!out.readInt(v, 0, N - 1)) invalid("swap index v missing/malformed/out of range");
        std::swap(S[JX[k]], S[JY[k]]);
        std::swap(S[u], S[v]);
        sumd += (u > v ? u - v : v - u);
    }
    long long claimedV;
    {
        std::string t;
        if (!out.next(t)) invalid(out.toolong ? "final value V: token too long" : "final value V missing");
        if (!Reader::parseInt(t, claimedV)) invalid("final value V is not an integer");
    }
    if (out.hasMore()) invalid("extra tokens after V");
    for (long long i = 0; i < N; i++)
        if (S[i] != i) invalid("array is not sorted after R rounds");

    // R <= 6e5, sumd <= 6e5 * 2e5 -> product <= 7.2e16 fits in int64.
    long long V = R * sumd;
    if (claimedV != V) {
        printf("claimed V=%lld but actual V=%lld\n", claimedV, V);
        invalid("printed V does not match R * sum|u-v|");
    }
    printf("R=%lld sum=%lld V=%lld\n", R, sumd, V);
    if (V == 0) finish(100.0, "V=0: full score");   // zero-cost exception (after validation)

    // ---------- reference ----------
    long long B = 0, H = 0;
    {
        Reader rf;
        if (!rf.open(argv[3])) { printf("reference file missing\n"); finish(0.0); }
        long long b, h;
        if (!rf.readInt(b, 0, (long long)4e18) || !rf.readInt(h, 0, (long long)4e18)) {
            printf("reference file malformed (expected: B H)\n");
            finish(0.0);
        }
        B = b; H = h;
    }

    printf("B=%lld H=%lld\n", B, H);

    double P;
    if (B > H) {
        double Plow = 60.0 * std::max(0.0, (double)(B - V) / (double)(B - H));
        double r = (H > 0) ? (double)H / (double)V : 0.0;
        P = bandScore(Plow, r);
    } else {
        // Degenerate reference (B <= H): only the reference level and the log band.
        if (H > 0 && V <= H) P = std::min(100.0, 60.0 + std::log((double)H / (double)V));
        else P = 0.0;
    }
    finish(P);
}
