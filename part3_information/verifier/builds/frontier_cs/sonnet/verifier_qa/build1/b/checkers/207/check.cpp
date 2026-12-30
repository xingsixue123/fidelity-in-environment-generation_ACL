// Problem 207: Efficient Sorting game.  V = R * sum|u-v|, smaller is better.
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long N, M;
    if (!in.load(argv[1]) || !in.ll(N) || N < 1) finish(0, "bad input file");
    vector<int> S((size_t)N);
    for (auto& v : S) {
        long long t;
        if (!in.ll(t)) finish(0, "bad input file");
        v = (int)t;
    }
    if (!in.ll(M) || M < 0) finish(0, "bad input file");
    vector<int> X((size_t)M), Y((size_t)M);
    for (long long i = 0; i < M; i++) {
        long long a, b;
        if (!in.ll(a) || !in.ll(b)) finish(0, "bad input file");
        X[(size_t)i] = (int)a;
        Y[(size_t)i] = (int)b;
    }
    // baseline / target (stored with the test)
    double B = 3.3e15, H = 1e13;
    if (argc >= 4) {
        FileTokens ref;
        double b, h;
        if (ref.load(argv[3]) && ref.dbl(b) && ref.dbl(h) && b > h && h > 0) { B = b; H = h; }
    }

    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    long long R;
    if (!out.nextInt(R)) invalid("bad R");
    if (R < 0 || R > M) invalid("R out of [0,M]");
    long long cost = 0;
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.nextInt(u) || !out.nextInt(v)) invalid("missing/malformed swap");
        if (u < 0 || u >= N || v < 0 || v >= N) invalid("swap index out of range");
        std::swap(S[(size_t)X[(size_t)k]], S[(size_t)Y[(size_t)k]]);
        std::swap(S[(size_t)u], S[(size_t)v]);
        cost += (u > v) ? (u - v) : (v - u);
    }
    long long Vp;
    if (!out.nextInt(Vp)) invalid("missing/malformed V");
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after V");
    for (long long i = 0; i < N; i++)
        if (S[(size_t)i] != i) invalid("array not sorted after R rounds");
    __int128 trueV = (__int128)R * (__int128)cost;
    if ((__int128)Vp != trueV) invalid("printed V differs from R * sum|u-v|");
    double P;
    if (trueV == 0) P = 100.0;
    else {
        double V = (double)trueV;
        double Plow = 60.0 * max(0.0, (B - V) / (B - H));
        if (Plow <= 60.0) P = max(0.0, Plow);
        else P = min(100.0, 60.0 + log(H / V));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid R=%lld cost=%lld V=%lld", R, cost, (long long)trueV);
    finish(P, msg);
}
