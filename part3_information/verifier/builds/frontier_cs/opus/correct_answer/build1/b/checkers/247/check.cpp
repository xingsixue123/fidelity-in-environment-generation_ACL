// Checker for problem 247 (make A = B with operations A_i <- A_j - 1, A_j <- A_i + 1, i < j).
// usage: check <input> <contestant output> <reference file: "No" or "Yes m_std">
#include <bits/stdc++.h>
#include "tok.h"
using namespace std;

static string lower(string s) { for (auto &c : s) c = (char)tolower((unsigned char)c); return s; }

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check in out [ref]");
    long long N;
    vector<long long> A, B;
    {
        TokReader in(argv[1]);
        if (!in.readInt(N, 1, 1000000)) finish(0, "bad input file");
        A.resize((size_t)N + 1); B.resize((size_t)N + 1);
        for (long long i = 1; i <= N; i++) if (!in.readInt(A[i], -1000000000, 1000000000)) finish(0, "bad input file");
        for (long long i = 1; i <= N; i++) if (!in.readInt(B[i], -1000000000, 1000000000)) finish(0, "bad input file");
    }
    // Exact feasibility: sums are invariant; for N>=3 adjacent ops permute c_k=A_k-k freely and op (1,3)
    // moves one unit of c between tokens, so equal sums suffice. For N=2 only two states are reachable.
    long long sa = 0, sb = 0;
    for (long long i = 1; i <= N; i++) { sa += A[i]; sb += B[i]; }
    bool same = true;
    for (long long i = 1; i <= N; i++) if (A[i] != B[i]) same = false;
    bool feasible;
    if (N >= 3) feasible = (sa == sb);
    else if (N == 2) feasible = same || (A[2] - 1 == B[1] && A[1] + 1 == B[2]);
    else feasible = same;

    long long mstd = -1;
    if (argc >= 4) {
        TokReader rf(argv[3]);
        string t;
        if (rf.ok() && rf.next(t) && lower(t) == "yes") {
            long long v;
            if (rf.readInt(v, 0, 1000000000000LL)) mstd = v;
        }
    }
    if (feasible && mstd < 0) {
        // no stored reference: 0 operations if already equal, else fall back to the documented lower bound 1
        mstd = same ? 0 : 1;
    }

    TokReader out(argv[2]);
    string ans;
    if (!out.next(ans) || out.tooLong) finish(0, "invalid: expected Yes or No");
    ans = lower(ans);
    if (ans == "no") {
        if (!out.atEOF()) finish(0, "invalid: extra tokens after No");
        if (feasible) finish(0, "wrong: answered No but the target is reachable");
        finish(100, "OK: correct No");
    }
    if (ans != "yes") finish(0, "invalid: expected Yes or No");
    if (!feasible) finish(0, "wrong: answered Yes but the target is unreachable");
    long long M;
    if (!out.readInt(M, 0, 4000000000000000000LL)) finish(0, "invalid: expected the number of operations M >= 0");
    // A count at or above 2*m_std scores 0 whatever follows (and a positive count when m_std=0 scores 0).
    if (mstd == 0 && M > 0) finish(0, "zero: reference needs no operation, positive count submitted");
    if (mstd > 0 && M >= 2 * mstd) {
        char b[160];
        snprintf(b, sizeof b, "zero: M=%lld >= 2*m_std=%lld (not validated further)", M, 2 * mstd);
        finish(0, b);
    }
    vector<long long> a = A;
    for (long long k = 0; k < M; k++) {
        long long i, j;
        if (!out.readInt(i, 1, N) || !out.readInt(j, 1, N)) finish(0, "invalid: expected M pairs 'i j' with 1<=i<j<=N");
        if (i >= j) finish(0, "invalid: operation needs i < j");
        long long ai = a[i], aj = a[j];
        a[i] = aj - 1;
        a[j] = ai + 1;
    }
    if (!out.atEOF()) finish(0, "invalid: extra tokens after the operations");
    for (long long i = 1; i <= N; i++)
        if (a[i] != B[i]) finish(0, "wrong: after the operations A != B");
    double P;
    if (M == 0) P = 100;
    else {
        double m = (double)M, ms = (double)mstd;
        double Plow = 60.0 * max(0.0, (2.0 * ms - m) / ms);
        P = (Plow <= 60.0) ? Plow : min(100.0, 60.0 + log(ms / m));
    }
    char b[160];
    snprintf(b, sizeof b, "OK M=%lld m_std=%lld", M, mstd);
    finish(P, b);
}
