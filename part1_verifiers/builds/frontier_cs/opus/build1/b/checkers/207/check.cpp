// Checker for problem 207: sorting a permutation against Jerry's swaps,
// minimising V = R * sum |u_k - v_k|.
// Reference file format: "B <baseline V>\nH <best V>\n" (whitespace separated).
#include "common.h"
#include <algorithm>
using namespace chk;

struct Ref { long long B = -1, H = -1; };

// Fallback table (keyed by FNV-1a hash of the input file) used only when the
// reference file is missing or unreadable. Filled from checkers/207/ref/*.ref.
#include "fallback.h"

static Ref readRef(int argc, char** argv, uint64_t inHash) {
    Ref r;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string key;
        long long v;
        while (rf.opened() && rf.token(key) && rf.readInt(v)) {
            if (key == "B") r.B = v;
            else if (key == "H") r.H = v;
        }
    }
    if (r.B < 0 || r.H < 0) {
        for (const auto& e : FALLBACK)
            if (e.hash == inHash) { r.B = e.B; r.H = e.H; }
    }
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long N, M;
    std::vector<int> A, X, Y;
    {
        Reader in(argv[1]);
        if (!in.readInt(N, 1, 10000000)) zero("bad input");
        A.resize(N);
        for (long long i = 0; i < N; i++) {
            long long v;
            if (!in.readInt(v, 0, N - 1)) zero("bad input");
            A[i] = (int)v;
        }
        if (!in.readInt(M, 0, 100000000)) zero("bad input");
        X.resize(M);
        Y.resize(M);
        for (long long j = 0; j < M; j++) {
            long long a, b;
            if (!in.readInt(a, 0, N - 1) || !in.readInt(b, 0, N - 1)) zero("bad input");
            X[j] = (int)a;
            Y[j] = (int)b;
        }
    }
    Ref ref = readRef(argc, argv, fileHash(argv[1]));
    if (ref.B < 0 || ref.H < 0) zero("internal error: no reference values for this test");

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    long long R;
    if (!out.readInt(R)) zero("missing / invalid R");
    if (R < 0 || R > M) zero("R out of range [0, M]");
    long long sum = 0;
    char msg[256];
    for (long long k = 0; k < R; k++) {
        long long u, v;
        if (!out.readInt(u, 0, N - 1) || !out.readInt(v, 0, N - 1)) {
            snprintf(msg, sizeof msg, "swap %lld missing or out of range", k);
            zero(msg);
        }
        std::swap(A[X[k]], A[Y[k]]);
        std::swap(A[u], A[v]);
        sum += (u > v) ? u - v : v - u;
    }
    long long printedV;
    if (!out.readInt(printedV)) zero("missing / invalid final value V");
    for (long long i = 0; i < N; i++)
        if (A[i] != i) zero("array is not sorted after R rounds");
    __int128 V128 = (__int128)R * (__int128)sum;
    if (V128 > (__int128)LLONG_MAX) zero("V overflows 64-bit integers");
    long long V = (long long)V128;
    if (printedV != V) {
        snprintf(msg, sizeof msg, "printed V=%lld but actual V=%lld", printedV, V);
        zero(msg);
    }
    double P;
    double B = (double)ref.B, H = (double)ref.H, v = (double)V;
    if (V == 0) P = 100.0;
    else if (B > H) {
        double Plow = 60.0 * std::max(0.0, (B - v) / (B - H));
        if (Plow <= 60.0) P = std::max(0.0, Plow);
        else P = std::min(100.0, 60.0 + std::log(H / v));
    } else {  // degenerate reference (never happens for the official tests)
        P = (v <= H && H > 0) ? std::min(100.0, 60.0 + std::log(H / v)) : 0.0;
    }
    snprintf(msg, sizeof msg, "OK R=%lld sum=%lld V=%lld B=%lld H=%lld", R, sum, V, ref.B, ref.H);
    finish(P, msg);
}
