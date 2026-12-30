// Checker for problem 207: sorting a permutation while Jerry swaps (minimise V).
#include "checklib.h"

using namespace chk;

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long N, M;
    if (!in.readLooseInt(N) || N < 1 || N > 10000000) finish(0.0, "bad test input");
    std::vector<int> S(N);
    for (long long i = 0; i < N; ++i) {
        long long v;
        if (!in.readLooseInt(v) || v < 0 || v >= N) finish(0.0, "bad test input (permutation)");
        S[i] = (int)v;
    }
    if (!in.readLooseInt(M) || M < 0) finish(0.0, "bad test input (M)");
    std::vector<int> JX(M), JY(M);
    for (long long j = 0; j < M; ++j) {
        long long a, b;
        if (!in.readLooseInt(a) || !in.readLooseInt(b) || a < 0 || a >= N || b < 0 || b >= N)
            finish(0.0, "bad test input (Jerry swaps)");
        JX[j] = (int)a;
        JY[j] = (int)b;
    }

    // Baseline B and target H (reference file "B <v> H <v>"; owner-supplied defaults otherwise).
    double B = 3.3e15, H = 1e13;
    {
        std::string ref = slurp(argc > 3 ? argv[3] : nullptr), v;
        if (refValue(ref, "B", v)) B = std::strtod(v.c_str(), nullptr);
        if (refValue(ref, "H", v)) H = std::strtod(v.c_str(), nullptr);
        if (!(B > H && H > 0)) {
            B = 3.3e15;
            H = 1e13;
        }
    }

    Reader out(argv[2]);
    checkOutputFile(out);
    long long R;
    if (out.readInt(R, 0, M) != TOK_OK) reject("first token must be an integer R with 0 <= R <= M");
    long long dist = 0;
    for (long long k = 0; k < R; ++k) {
        long long u, v;
        if (out.readInt(u, 0, N - 1) != TOK_OK || out.readInt(v, 0, N - 1) != TOK_OK)
            reject(fmt("round %lld: missing or invalid indices", k));
        std::swap(S[JX[k]], S[JY[k]]);
        std::swap(S[u], S[v]);
        dist += (u > v ? u - v : v - u);
    }
    long long Vc;
    if (out.readInt(Vc, 0, 4000000000000000000LL) != TOK_OK) reject("missing or invalid final value V");
    if (!out.atEOF()) reject("extra content after V");
    for (long long i = 0; i < N; ++i)
        if (S[i] != i) reject(fmt("array not sorted after %lld rounds (position %lld holds %d)", R, i, S[i]));
    __int128 Vt = (__int128)R * dist;
    if ((__int128)Vc != Vt) reject(fmt("printed V=%lld differs from R*sum|u-v| = %lld*%lld", Vc, R, dist));

    double V = (double)Vc;
    double P;
    if (Vc == 0)
        P = 100.0;
    else {
        double low = 60.0 * std::max(0.0, (B - V) / (B - H));
        P = bandScore(low, H / V);
    }
    finish(P, fmt("OK: R=%lld sum=%lld V=%lld (B=%.6g H=%.6g)", R, dist, Vc, B, H));
}
