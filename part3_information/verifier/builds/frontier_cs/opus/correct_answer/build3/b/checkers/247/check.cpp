// Checker for problem 247 (A_i <- A_j - 1, A_j <- A_i + 1 operations).
// Usage: check <input> <contestant output> <reference>
// Reference file: "MSTD <operation count of the stored reference solution>" (only needed when
// the instance is feasible). Feasibility itself is decided here exactly:
//   N == 2 : reachable set of A is {A, (A2-1, A1+1)}
//   N >= 3 : reachable iff sum(A) == sum(B)
#include "cklib.h"
#include <vector>
#include <cctype>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out ref");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long N = inInt(in, "N");
    if (N < 2 || N > 1000000) judgeError("bad N");
    std::vector<long long> A(N + 1), B(N + 1);
    for (long long i = 1; i <= N; ++i) A[i] = inInt(in, "A_i");
    for (long long i = 1; i <= N; ++i) B[i] = inInt(in, "B_i");
    long long sa = 0, sb = 0;
    for (long long i = 1; i <= N; ++i) { sa += A[i]; sb += B[i]; }
    bool same = (A == B);
    bool feasible;
    if (N == 2) feasible = same || (B[1] == A[2] - 1 && B[2] == A[1] + 1);
    else feasible = (sa == sb);

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    std::string word;
    int st = out.token(word, 16);
    if (st != 1) reject("expected Yes or No");
    std::string lw;
    for (char c : word) lw.push_back((char)std::tolower((unsigned char)c));
    if (lw != "yes" && lw != "no") reject("first token must be Yes or No, got '" + word + "'");

    if (!feasible) {
        if (lw == "yes") reject("the goal is not achievable but the output says Yes");
        needEOF(out);
        finish(100.0, "OK correct No");
    }
    if (lw == "no") reject("the goal is achievable but the output says No");

    long long mstd = -1;
    {
        std::string v;
        if (argc >= 4 && refLookup(argv[3], "MSTD", v)) {
            if (!parseInt(v, 0, 1000000000LL, mstd)) judgeError("bad MSTD in reference file");
        } else judgeError("reference file missing MSTD");
    }
    if (same) mstd = 0;   // the reference never needs operations when A == B

    long long M = needInt(out, 0, 4000000000000000000LL, "number of operations M");
    // Any count >= 2*m_std (or > 0 when m_std == 0) scores 0 regardless of validity.
    const long long HUGE_M = 20000000;
    if (M > HUGE_M && (mstd == 0 || M >= 2 * mstd))
        finish(0.0, "operation count " + std::to_string(M) + " >= 2*m_std: 0 points");
    if (M > HUGE_M) reject("unreasonably many operations");
    std::vector<long long> a = A;
    for (long long k = 0; k < M; ++k) {
        long long i = needInt(out, 1, N, "i");
        long long j = needInt(out, 1, N, "j");
        if (!(i < j)) reject("operation " + std::to_string(k + 1) + ": need 1 <= i < j <= N");
        long long ai = a[i], aj = a[j];
        a[i] = aj - 1;
        a[j] = ai + 1;
    }
    needEOF(out);
    for (long long i = 1; i <= N; ++i)
        if (a[i] != B[i]) reject("after the operations A != B (first difference at index " + std::to_string(i) + ")");

    double P;
    if (M == 0) P = 100.0;                        // valid zero-operation sequence (only possible if A == B)
    else if (mstd == 0) P = 0.0;                  // m_std = 0 and a positive count
    else {
        double plow = 60.0 * std::max(0.0, (2.0 * (double)mstd - (double)M) / (double)mstd);
        P = (plow <= 60.0) ? plow : upperBand((double)mstd / (double)M);
    }
    finish(P, "OK m=" + std::to_string(M) + " m_std=" + std::to_string(mstd));
}
