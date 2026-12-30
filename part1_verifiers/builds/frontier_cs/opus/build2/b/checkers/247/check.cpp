// Checker for problem 247 (A_i <- A_j - 1, A_j <- A_i + 1).
// Usage: check <input> <contestant output> <reference>
// Reference file: "<feasible 0/1> <m_std>" (m_std = -1 for infeasible instances).
#include "tok.h"
#include <vector>
#include <algorithm>
#include <cctype>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 4) chk::invalid("usage: check <in> <out> <ref>");
    // ---- input ----
    chk::Reader in;
    if (!in.open(argv[1])) chk::invalid("cannot open input");
    long long N;
    if (!in.readInt(N, 1, 1000000)) chk::invalid("bad input N");
    vector<long long> A(N), B(N);
    for (auto& x : A) if (!in.readInt(x, -1000000000LL, 1000000000LL)) chk::invalid("bad input A");
    for (auto& x : B) if (!in.readInt(x, -1000000000LL, 1000000000LL)) chk::invalid("bad input B");

    // ---- feasibility (exact rule, see DECISIONS.md) ----
    bool feasible;
    if (A == B) feasible = true;
    else if (N == 1) feasible = false;
    else if (N == 2) feasible = (B[0] == A[1] - 1 && B[1] == A[0] + 1);
    else {
        long long sa = 0, sb = 0;
        for (int i = 0; i < N; i++) { sa += A[i]; sb += B[i]; }
        feasible = (sa == sb);
    }

    // ---- reference ----
    long long mstd = -1;
    {
        chk::Reader rf;
        long long flag;
        if (rf.open(argv[3]) && rf.readInt(flag, 0, 1)) {
            long long v;
            if (rf.readInt(v, -1, 1000000000000LL)) mstd = v;
            if ((flag == 1) != feasible) printf("WARNING: reference feasibility flag disagrees with rule; using rule\n");
        }
    }
    if (A == B) mstd = 0;  // the only sensible reference when nothing needs to change
    if (feasible && mstd < 0) {
        printf("ERROR: no reference m_std for a feasible instance\n");
        chk::finish(0.0);
    }

    // ---- contestant output ----
    chk::Reader out;
    if (!out.open(argv[2])) chk::invalid("cannot open output");
    string t;
    if (!out.next(t)) chk::invalid("empty output / first token missing or too long");
    string lt = t; for (auto& c : lt) c = (char)tolower((unsigned char)c);
    if (lt != "yes" && lt != "no") chk::invalid("first token must be Yes or No");
    if (lt == "no") {
        if (out.hasMore()) chk::invalid("extra tokens after No");
        if (feasible) chk::invalid("answered No but the goal is achievable");
        chk::finish(100.0, "correct No");
    }
    // Yes
    if (!feasible) chk::invalid("answered Yes but the goal is not achievable");
    long long m;
    if (!out.readInt(m, 0, 4000000000000000000LL)) chk::invalid("bad operation count M");
    if (mstd == 0 && m != 0) chk::invalid("reference uses 0 operations; any positive count receives 0");
    if (mstd > 0 && m >= 2 * mstd) {
        printf("M=%lld >= 2*m_std=%lld: lower band is already 0 (operations not inspected)\n", m, 2 * mstd);
        chk::finish(0.0);
    }
    for (long long k = 0; k < m; k++) {
        long long i, j;
        if (!out.readInt(i, 1, N) || !out.readInt(j, 1, N)) chk::invalid("bad/missing operation indices");
        if (!(i < j)) chk::invalid("operation must satisfy i < j");
        long long ai = A[i - 1], aj = A[j - 1];
        A[i - 1] = aj - 1;
        A[j - 1] = ai + 1;
    }
    if (out.hasMore()) chk::invalid("extra tokens after the operation list");
    if (A != B) chk::invalid("final sequence differs from B");

    printf("valid: M=%lld m_std=%lld\n", m, mstd);
    if (m == 0) chk::finish(100.0, "zero operations");
    double Plow = 60.0 * max(0.0, (2.0 * mstd - (double)m) / (double)mstd);
    double r = (double)mstd / (double)m;
    chk::finish(chk::bandScore(Plow, r));
}
