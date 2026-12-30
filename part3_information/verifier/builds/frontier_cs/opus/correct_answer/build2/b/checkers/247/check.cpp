// Checker for problem 247: A_i <- A_j - 1, A_j <- A_i + 1 (i < j); reach B in few operations.
#include "checker_common.h"
#include <cctype>
using namespace chk;

static std::string lower(std::string s) { for (auto& c : s) c = (char)std::tolower((unsigned char)c); return s; }

static void run(const char* inP, const char* outP, const char* refP) {
    Reader in(inP);
    if (!in.ok()) finish(0, "cannot open input");
    long long N = needInt(in, "N");
    if (N < 1 || N > 100000) finish(0, "bad input");
    std::vector<long long> A((size_t)N + 1), B((size_t)N + 1);
    for (long long i = 1; i <= N; ++i) A[i] = needInt(in, "A_i");
    for (long long i = 1; i <= N; ++i) B[i] = needInt(in, "B_i");

    // Exact feasibility: N>=3 -> reachable iff sums are equal (verified by
    // exhaustive search on small cases); N=2 -> only A and (A2-1, A1+1); N=1 -> A.
    bool same = (A == B);
    bool feasible;
    if (N == 1) feasible = same;
    else if (N == 2) feasible = same || (B[1] == A[2] - 1 && B[2] == A[1] + 1);
    else {
        long long sa = 0, sb = 0;
        for (long long i = 1; i <= N; ++i) { sa += A[i]; sb += B[i]; }
        feasible = (sa == sb);
    }

    Reader out(outP);
    if (!out.ok()) reject("cannot open output");
    std::string ans = lower(needTok(out, "Yes/No"));
    if (ans == "no") {
        needEnd(out);
        if (feasible) reject("answered No, but A can be transformed into B");
        finish(100, "OK correct No");
    }
    if (ans != "yes") reject("first token must be Yes or No");
    if (!feasible) reject("answered Yes, but the transformation is impossible");

    long long mstd = -1;
    if (same) mstd = 0;
    else {
        Reader ref(refP);
        std::string t;
        if (ref.ok() && ref.next(t) == 1) parseInt(t, mstd);
        if (mstd <= 0) finish(0, "missing reference value m_std");
    }

    long long m = needInt(out, "M");
    if (m < 0) reject("negative number of operations");
    if (mstd == 0) {
        if (m != 0) finish(0, "A already equals B: m_std=0 and a positive count receives 0");
        needEnd(out);
        finish(100, "OK zero operations, A == B");
    }
    // m >= 2*m_std scores 0 regardless of validity; do not bother simulating.
    if (m >= 2 * mstd) finish(0, "m=" + std::to_string(m) + " >= 2*m_std=" + std::to_string(2 * mstd) + ": 0 points");

    std::vector<long long> C = A;
    for (long long k = 0; k < m; ++k) {
        long long i = needInt(out, "i"), j = needInt(out, "j");
        if (i < 1 || j > N || i >= j) reject("operation " + std::to_string(k + 1) + ": need 1 <= i < j <= N");
        long long ai = C[i], aj = C[j];
        C[i] = aj - 1;
        C[j] = ai + 1;
    }
    needEnd(out);
    if (C != B) reject("after the operations A != B");

    double L = 60.0 * std::max(0.0, (double)(2 * mstd - m) / (double)mstd);
    double P = (m == 0) ? 100 : bandScore(L, (double)mstd / (double)m);
    char msg[200];
    std::snprintf(msg, sizeof msg, "OK m=%lld m_std=%lld lowband=%.6f", m, mstd, L);
    finish(P, msg);
}
CHECKER_MAIN(run)
