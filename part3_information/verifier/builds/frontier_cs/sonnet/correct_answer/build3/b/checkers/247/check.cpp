// Problem 247: transform A into B with operations (i<j): A_i <- A_j-1, A_j <- A_i+1; minimise the number of operations.
// Feasibility (derived by exhaustive search for small N, see DECISIONS.md): sum(A)==sum(B) and
//   N>=3, or N==2 and B in { A, (A2-1, A1+1) }.
// Output: "Yes" + M + M pairs, or "No".  Correct "No" -> 100.  Valid "Yes": score from m vs m_std (ref file).
#include "common.h"

static bool feasible(const vector<ll>& A, const vector<ll>& B) {
    ll sa = 0, sb = 0;
    for (size_t i = 0; i < A.size(); i++) { sa += A[i]; sb += B[i]; }
    if (sa != sb) return false;
    if (A == B) return true;
    size_t n = A.size();
    if (n <= 1) return false;
    if (n == 2) return B[0] == A[1] - 1 && B[1] == A[0] + 1;
    return true;
}

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll N; in.nextInt(N);
    vector<ll> A(N), B(N);
    for (auto& x : A) in.nextInt(x);
    for (auto& x : B) in.nextInt(x);
    bool feas = feasible(A, B);
    Reader out; load_output(out, argv[2]);
    string w;
    if (!out.nextWord(w)) fail("empty output");
    for (auto& c : w) c = tolower((unsigned char)c);
    if (w != "yes" && w != "no") fail("first token must be Yes or No");
    if (w == "no") {
        if (!out.atEnd()) fail("extra tokens after No");
        if (feas) { printf("answered No but the instance is feasible\n"); emit_points(0); return; }
        printf("correct No\n"); emit_points(100); return;
    }
    ll M;
    if (!out.nextInt(M) || M < 0) fail("missing/invalid operation count");
    vector<ll> C = A;
    for (ll k = 0; k < M; k++) {
        ll i, j;
        if (!out.nextInt(i) || !out.nextInt(j)) fail("truncated operation list");
        if (i < 1 || j > N || i >= j) fail("operation needs 1 <= i < j <= N");
        ll ai = C[i - 1], aj = C[j - 1];
        C[i - 1] = aj - 1; C[j - 1] = ai + 1;
    }
    if (!out.atEnd()) fail("extra tokens after the operations");
    if (C != B) fail("final sequence differs from B");
    ll mstd = -1;
    if (argc > 3) {
        string s = read_small_file(argv[3]);
        if (!s.empty() && (isdigit((unsigned char)s[0]))) mstd = atoll(s.c_str());
    }
    double P;
    if (M == 0) P = 100;
    else if (mstd == 0) P = 0;
    else if (mstd < 0) P = 60;     // no reference available
    else {
        double Plow = 60.0 * max(0.0, (2.0 * mstd - (double)M) / (double)mstd);
        P = score_min_ratio((double)M, (double)mstd, Plow);
    }
    printf("N=%lld m=%lld m_std=%lld\n", N, M, mstd);
    emit_points(P);
}
CHECKER_MAIN(run)
