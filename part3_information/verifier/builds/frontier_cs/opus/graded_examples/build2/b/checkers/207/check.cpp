// Checker for problem 207: sort a permutation while Jerry swaps; minimise V = R * sum |u_k - v_k|.
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long N, M;
    if (!in.readInt(N) || N < 1 || N > 10000000) zero("bad input");
    std::vector<int> S(N);
    for (long long i = 0; i < N; i++) { long long v; if (!in.readInt(v) || v < 0 || v >= N) zero("bad input"); S[i] = (int)v; }
    if (!in.readInt(M) || M < 0) zero("bad input");
    std::vector<int> X(M), Y(M);
    for (long long j = 0; j < M; j++) { long long a, b; if (!in.readInt(a) || !in.readInt(b) || a < 0 || b < 0 || a >= N || b >= N) zero("bad input"); X[j] = (int)a; Y[j] = (int)b; }

    // reference: "B H" (baseline and best_value), see DECISIONS.md
    long double B = -1, H = -1;
    if (argc >= 4) { Reader rf(argv[3]); double b, h; if (rf.readDouble(b) && rf.readDouble(h)) { B = b; H = h; } }
    if (B < 0 || H < 0) {
        // fallback only (refs are shipped for all official tests): B = c * Rmin^2 * N with the calibrated
        // c, and H = 0.3264 * B (ratio of our optimised value to B on the official tests)
        auto needed = [&](long long R) {
            std::vector<int> p(S); for (long long k = 0; k < R; k++) std::swap(p[X[k]], p[Y[k]]);
            std::vector<char> vis(N, 0); long long c = 0;
            for (long long i = 0; i < N; i++) if (!vis[i]) { c++; for (long long j = i; !vis[j]; j = p[j]) vis[j] = 1; }
            return N - c;
        };
        long long lo = 0, hi = M;
        while (lo < hi) { long long mid = (lo + hi) / 2; if (needed(mid) <= mid) hi = mid; else lo = mid + 1; }
        B = 0.4102469213L * (long double)lo * (long double)lo * (long double)N;
        H = 0.3264L * B;
    }

    Reader out(argv[2]);
    long long R;
    if (!out.readInt(R)) zero("cannot read R");
    if (R < 0 || R > M) zero("R must satisfy 0 <= R <= M");
    __int128 sum = 0;
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.readInt(u) || !out.readInt(v)) zero("cannot read swap (fewer than R lines)");
        if (u < 0 || u >= N || v < 0 || v >= N) zero("swap index out of range");
        std::swap(S[X[k]], S[Y[k]]);
        std::swap(S[u], S[v]);
        sum += (u > v ? u - v : v - u);
    }
    long long Vclaim;
    if (!out.readInt(Vclaim)) zero("cannot read V on the last line");
    if (!out.atEof()) zero("extra data after V");
    for (long long i = 0; i < N; i++) if (S[i] != i) zero("array is not sorted after R rounds");
    __int128 V = sum * (__int128)R;
    if (V != (__int128)Vclaim) zero("reported V does not match R * sum |u-v|");
    long double v = (long double)V;
    double P;
    if (V == 0) P = 100.0;
    else {
        long double Pl = (B > H) ? 60.0L * std::max((long double)0, (B - v) / (B - H)) : (v <= H ? 60.0L : 0.0L);
        if (Pl <= 60) P = (double)Pl;
        else P = std::min(100.0, 60.0 + (double)std::log(H / v));
    }
    char b[200]; std::snprintf(b, sizeof b, "valid: R=%lld V=%lld baseline B=%.0Lf best H=%.0Lf", R, Vclaim, B, H);
    finish(P, b);
}
