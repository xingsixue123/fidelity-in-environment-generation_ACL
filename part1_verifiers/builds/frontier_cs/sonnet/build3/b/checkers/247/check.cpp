// Problem 247: transform A into B with ops (i<j): A_i <- A_j - 1, A_j <- A_i + 1. Usage: check <input> <output> <ref>
// ref file: single integer m_std (>=0), or -1 when the instance is infeasible.
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    int N;
    vector<long long> A, B;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d", &N) != 1 || N < 2) finish(0, "bad input file");
        A.resize(N); B.resize(N);
        for (int i = 0; i < N; ++i) if (fscanf(f, "%lld", &A[i]) != 1) finish(0, "bad input file");
        for (int i = 0; i < N; ++i) if (fscanf(f, "%lld", &B[i]) != 1) finish(0, "bad input file");
        fclose(f);
    }
    // Feasibility (proved): the ops generate, in E_k = A_k - k coordinates, all permutations and all
    // zero-sum integer translations when N>=3; for N=2 only the identity and the single swap.
    long long sa = 0, sb = 0;
    for (int i = 0; i < N; ++i) { sa += A[i]; sb += B[i]; }
    bool feasible;
    if (N == 2) feasible = (A == B) || (B[0] == A[1] - 1 && B[1] == A[0] + 1);
    else feasible = (sa == sb);
    long long mstd = -2;   // unknown
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt)) { long long v; if (parseInt(rt[0], v) && v >= -1) mstd = v; }
    }
    if (mstd == -1 && feasible) feasible = false;   // trust the stored reference if it says No
    if (mstd >= 0 && !feasible) mstd = -1;

    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    if (!tk.next(t)) fail("empty output");
    if (t == "No") {
        if (!tk.atEnd()) fail("extra tokens after No");
        if (feasible) fail("answered No but the target is reachable");
        finish(100, "correct No");
    }
    if (t != "Yes") fail("first token must be Yes or No");
    if (!feasible) fail("answered Yes but the target is unreachable");
    long long M;
    if (!tk.next(t) || !parseInt(t, M)) fail("M is not an integer");
    if (M < 0) fail("negative M");
    if (M > (long long)ob.d.size()) fail("fewer operations than M");
    vector<long long> cur = A;
    for (long long k = 0; k < M; ++k) {
        long long i, j;
        if (!tk.next(t) || !parseInt(t, i)) fail("missing/invalid i");
        if (!tk.next(t) || !parseInt(t, j)) fail("missing/invalid j");
        if (i < 1 || j > N || i >= j) fail("operation indices must satisfy 1<=i<j<=N");
        long long ai = cur[i - 1], aj = cur[j - 1];
        cur[i - 1] = aj - 1;
        cur[j - 1] = ai + 1;
    }
    if (!tk.atEnd()) fail("extra tokens after the operations");
    if (cur != B) fail("final sequence differs from B");
    if (mstd < 0) mstd = 2LL * N;   // fallback only when no reference file is available
    double P;
    if (mstd == 0) P = (M == 0) ? 100.0 : 0.0;
    else if (M == 0) P = 100.0;
    else {
        double Pl = 60.0 * max(0.0, (2.0 * mstd - (double)M) / (double)mstd);
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log((double)mstd / (double)M));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: m=%lld m_std=%lld", M, mstd);
    finish(P, msg);
}
