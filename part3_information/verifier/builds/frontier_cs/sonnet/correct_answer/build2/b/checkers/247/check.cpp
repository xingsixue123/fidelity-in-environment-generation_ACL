// Problem 247: transform A into B with operations (i,j): A_i <- A_j - 1, A_j <- A_i + 1.
// Reference file: single integer m_std (operation count of the stored reference solution).
// Feasibility: equal sums (necessary); for N>=3 it is also sufficient; N==2: B==A or B==(A2-1,A1+1).
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    Tok ti(fi);
    auto rd = [&](ll& v) { if (!ti.next() || !parse_ll(ti.tok, v)) reject("bad input file"); };
    ll N; rd(N);
    std::vector<ll> A(N + 1), B(N + 1);
    for (ll i = 1; i <= N; i++) rd(A[i]);
    for (ll i = 1; i <= N; i++) rd(B[i]);
    fclose(fi);
    ll mstd = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (!v.empty()) parse_ll(v[0].c_str(), mstd);
    }
    ll sa = 0, sb = 0;
    for (ll i = 1; i <= N; i++) { sa += A[i]; sb += B[i]; }
    bool feasible = (sa == sb);
    if (feasible && N == 2) feasible = (A[1] == B[1] && A[2] == B[2]) || (B[1] == A[2] - 1 && B[2] == A[1] + 1);
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    if (!tk.next() || tk.tooLong) reject("empty output");
    std::string ans = tk.tok;
    if (ans == "No") {
        if (!tk.atEOF()) reject("extra tokens after No");
        if (feasible) reject("answered No but the transformation is possible");
        finish(100.0, "correct No");
    }
    if (ans != "Yes") reject("first token must be Yes or No");
    if (!feasible) reject("answered Yes but the transformation is impossible");
    ll M;
    if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, M)) reject("missing operation count");
    if (M < 0 || M > 10000000) reject("operation count out of range");
    for (ll k = 0; k < M; k++) {
        ll i, j;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, i)) reject("missing/bad i");
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, j)) reject("missing/bad j");
        if (i < 1 || j > N || i >= j) reject("operation must satisfy 1 <= i < j <= N");
        ll ai = A[i], aj = A[j];
        A[i] = aj - 1; A[j] = ai + 1;
    }
    if (!tk.atEOF()) reject("extra tokens after the operations");
    for (ll i = 1; i <= N; i++) if (A[i] != B[i]) { printf("position %lld differs\n", i); reject("final sequence differs from B"); }
    printf("m=%lld m_std=%lld\n", M, mstd);
    if (mstd < 0) finish(60.0, "no reference available");
    if (mstd == 0) finish(M == 0 ? 100.0 : 0.0);
    if (M == 0) finish(100.0);
    double ms = (double)mstd, m = (double)M;
    double Pl = 60.0 * std::max(0.0, (2.0 * ms - m) / ms);
    double P;
    if (Pl <= 60.0) P = Pl;
    else P = std::min(100.0, 60.0 + log(ms / m));
    finish(P);
}
