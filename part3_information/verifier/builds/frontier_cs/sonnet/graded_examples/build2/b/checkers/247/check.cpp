// Checker for 247: transform A into B with operations (i<j): (A_i, A_j) <- (A_j - 1, A_i + 1)
// reference file: "No"  (the instance is infeasible)   or   "Yes <m_std>"  (feasible; m_std = reference operation count)
// If no reference is given: sums differ -> "No"; otherwise a loose fallback m_std = 4*N (documented in DECISIONS.md).
#include "tok.h"
#include <vector>
#include <algorithm>
#include <string>

typedef long long ll;

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    int N;
    std::vector<ll> A, B;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d", &N) != 1 || N < 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        A.resize(N); B.resize(N);
        for (auto& x : A) if (fscanf(f, "%lld", &x) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        for (auto& x : B) if (fscanf(f, "%lld", &x) != 1) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    bool refYes = true;
    ll mstd = -1;
    if (argc >= 4) {
        FILE* g = fopen(argv[3], "r");
        if (g) {
            char w[32];
            if (fscanf(g, "%31s", w) == 1) {
                if (std::string(w) == "No") { refYes = false; mstd = 0; }
                else if (std::string(w) == "Yes") {
                    ll v;
                    if (fscanf(g, "%lld", &v) == 1 && v >= 0) mstd = v;
                }
            }
            fclose(g);
        }
    }
    if (mstd < 0) {
        ll sa = 0, sb = 0;
        for (int i = 0; i < N; i++) { sa += A[i]; sb += B[i]; }
        if (sa != sb) { refYes = false; mstd = 0; }
        else { refYes = true; mstd = (A == B) ? 0 : 4LL * N; }
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    char b[64];
    if (t.next(b, sizeof b) != 1) fail("empty output");
    std::string ans = b;
    if (ans == "No") {
        if (!t.atEof()) fail("extra tokens after No");
        if (!refYes) { printf("correct No\n"); emit(100); }
        else { printf("said No but the instance is feasible\n"); emit(0); }
        return 0;
    }
    if (ans != "Yes") fail("first token must be Yes or No");
    if (t.next(b, sizeof b) != 1) fail("missing M");
    ll M;
    if (!parseLL(b, M) || M < 0) fail("bad M");
    if (!refYes) { printf("instance is infeasible per the reference but a sequence was given\n"); }
    // any M >= 2*m_std earns 0 whatever it is; do not simulate absurdly long outputs
    if (refYes && M >= 2 * mstd && M > 3000000) { printf("M too large (>= 2*m_std)\n"); emit(0); return 0; }
    std::vector<ll> C = A;
    for (ll k = 0; k < M; k++) {
        ll i, j;
        if (t.next(b, sizeof b) != 1 || !parseLL(b, i)) fail("missing / malformed i");
        if (t.next(b, sizeof b) != 1 || !parseLL(b, j)) fail("missing / malformed j");
        if (i < 1 || j > N || i >= j) fail("operation indices must satisfy 1 <= i < j <= N");
        ll ai = C[i - 1], aj = C[j - 1];
        C[i - 1] = aj - 1;
        C[j - 1] = ai + 1;
    }
    if (!t.atEof()) fail("extra tokens after the operations");
    if (C != B) fail("final sequence differs from B");
    double P;
    if (mstd == 0) P = (M == 0) ? 100.0 : 0.0;
    else if (M == 0) P = 100.0;
    else {
        double Pl = 60.0 * std::max(0.0, (2.0 * mstd - (double)M) / (double)mstd);
        P = (Pl <= 60.0) ? Pl : std::min(100.0, 60.0 + log((double)mstd / (double)M));
    }
    printf("M=%lld m_std=%lld\n", M, mstd);
    emit(P);
    return 0;
}
