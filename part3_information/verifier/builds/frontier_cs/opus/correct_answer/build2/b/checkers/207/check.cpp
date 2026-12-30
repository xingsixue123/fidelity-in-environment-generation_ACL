// Checker for problem 207: sorting against Jerry's swaps, minimise R * sum|u-v|.
#include "checker_common.h"
using namespace chk;

static void run(const char* inP, const char* outP, const char* refP) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long N = needInt(in, "N");
    if (N < 1 || N > 10000000) finish(0, "bad input");
    std::vector<int> S((size_t)N);
    for (long long i = 0; i < N; ++i) S[i] = (int)needInt(in, "S_i");
    long long M = needInt(in, "M");
    if (M < 0 || M > 100000000) finish(0, "bad input");
    std::vector<int> X((size_t)M), Y((size_t)M);
    for (long long j = 0; j < M; ++j) { X[j] = (int)needInt(in, "X_j"); Y[j] = (int)needInt(in, "Y_j"); }

    // Reference file: "B H" (baseline value, best_value).
    Reader ref(refP);
    double B = -1, H = -1;
    {
        std::string t1, t2;
        long long b, h;
        if (ref.ok() && ref.next(t1) == 1 && ref.next(t2) == 1 && parseInt(t1, b) && parseInt(t2, h)) {
            B = (double)b; H = (double)h;
        }
    }
    if (B < 0 || H < 0) finish(0, "missing reference values");

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    long long R = needInt(out, "R");
    if (R < 0 || R > M) reject("R must satisfy 0 <= R <= M");
    long long sum = 0;
    for (long long k = 0; k < R; ++k) {
        long long u = needInt(out, "u_k"), v = needInt(out, "v_k");
        if (u < 0 || u >= N || v < 0 || v >= N) reject("swap index out of range in round " + std::to_string(k));
        std::swap(S[X[k]], S[Y[k]]);   // Jerry first
        std::swap(S[u], S[v]);         // then the contestant
        sum += (u > v ? u - v : v - u);
    }
    long long claimedV = needInt(out, "V");
    needEnd(out);
    for (long long i = 0; i < N; ++i)
        if (S[i] != i) reject("array is not sorted after R rounds (first wrong index " + std::to_string(i) + ")");
    long long V = R * sum;  // <= 6e5 * 6e5 * 2e5 < 9.2e18
    if (claimedV != V)
        reject("printed V=" + std::to_string(claimedV) + " differs from the actual value " + std::to_string(V));

    double P, Lw = 0;
    if (V == 0) P = 100;
    else {
        double Vd = (double)V;
        if (B > H) {
            Lw = 60.0 * std::max(0.0, (B - Vd) / (B - H));
            P = (Lw > 60 && H > 0) ? std::min(100.0, 60.0 + std::log(H / Vd)) : std::max(0.0, std::min(Lw, 60.0));
        } else {  // degenerate reference: only the reference level itself counts
            P = (Vd <= H && H > 0) ? std::min(100.0, 60.0 + std::log(H / Vd)) : 0;
        }
    }
    char msg[256];
    std::snprintf(msg, sizeof msg, "OK R=%lld sum=%lld V=%lld B=%.0f H=%.0f lowband=%.6f", R, sum, V, B, H, Lw);
    finish(P, msg);
}
CHECKER_MAIN(run)
