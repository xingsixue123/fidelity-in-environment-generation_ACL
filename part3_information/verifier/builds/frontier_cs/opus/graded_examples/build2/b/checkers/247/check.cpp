// Checker for problem 247: make A equal to B with operations (A_i, A_j) <- (A_j - 1, A_i + 1), i < j.
#include "tok.h"
#include <vector>
#include <string>
#include <algorithm>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long N;
    if (!in.readInt(N) || N < 1 || N > 1000000) zero("bad input");
    std::vector<long long> A(N), B(N);
    for (auto &x : A) if (!in.readInt(x)) zero("bad input");
    for (auto &x : B) if (!in.readInt(x)) zero("bad input");

    // Feasibility (proved in DECISIONS.md): N>=3: possible iff sums are equal;
    // N==2: possible iff B==A or B==(A2-1, A1+1); N==1: iff A==B.
    long long sa = 0, sb = 0; for (long long i = 0; i < N; i++) { sa += A[i]; sb += B[i]; }
    bool feasible;
    if (A == B) feasible = true;
    else if (N == 1) feasible = false;
    else if (N == 2) feasible = (B[0] == A[1] - 1 && B[1] == A[0] + 1);
    else feasible = (sa == sb);

    long long mstd = -1;
    if (argc >= 4) {
        Reader rf(argv[3]); std::string w;
        if (rf.readWord(w)) {
            if (w == "Yes") { long long v; if (rf.readInt(v) && v >= 0) mstd = v; }
        }
    }
    if (feasible && mstd < 0) {
        // fallback only (refs are shipped for all official tests): 2.3 x the assignment lower bound
        if (A == B) mstd = 0;
        else if (N > 2000) { long long d = 0; for (long long i = 0; i < N; i++) d += std::llabs(A[i] - B[i]); mstd = std::max(1LL, d); }
        else {
            int n = (int)N; const long long INF = (long long)4e18;
            std::vector<std::vector<long long>> c(n + 1, std::vector<long long>(n + 1, 0));
            for (int s = 0; s < n; s++) for (int t = 0; t < n; t++) {
                long long d = B[t] - A[s], r;
                if (t > s) r = std::max(d, 1LL); else if (t < s) r = std::max(d + 1, 0LL); else r = d == 0 ? 0 : (d > 0 ? d + 1 : 1);
                c[s + 1][t + 1] = r;
            }
            std::vector<long long> u(n + 1), v(n + 1); std::vector<int> p(n + 1), way(n + 1);
            for (int i = 1; i <= n; i++) {
                p[0] = i; int j0 = 0; std::vector<long long> minv(n + 1, INF); std::vector<char> used(n + 1, 0);
                do { used[j0] = 1; int i0 = p[j0], j1 = 0; long long delta = INF;
                    for (int j = 1; j <= n; j++) if (!used[j]) { long long cur = c[i0][j] - u[i0] - v[j]; if (cur < minv[j]) { minv[j] = cur; way[j] = j0; } if (minv[j] < delta) { delta = minv[j]; j1 = j; } }
                    for (int j = 0; j <= n; j++) if (used[j]) { u[p[j]] += delta; v[j] -= delta; } else minv[j] -= delta;
                    j0 = j1; } while (p[j0] != 0);
                do { int j1 = way[j0]; p[j0] = p[j1]; j0 = j1; } while (j0);
            }
            mstd = std::max(1LL, (long long)std::llround(2.3 * (double)(-v[0])));
        }
    }

    Reader out(argv[2]);
    std::string ans;
    if (!out.readWord(ans)) zero("empty output");
    if (ans == "No") {
        if (!out.atEof()) zero("extra data after No");
        if (feasible) zero("answered No, but the goal is achievable");
        finish(100.0, "correct No");
    }
    if (ans != "Yes") zero("first token must be Yes or No");
    if (!feasible) zero("answered Yes, but the goal is not achievable");
    long long M;
    if (!out.readInt(M) || M < 0) zero("cannot read M");
    std::vector<long long> a = A;
    for (long long k = 0; k < M; k++) {
        long long i, j;
        if (!out.readInt(i) || !out.readInt(j)) zero("cannot read operation (fewer than M pairs)");
        if (i < 1 || j > N || i >= j) zero("operation must satisfy 1 <= i < j <= N");
        long long x = a[i - 1], y = a[j - 1];
        a[i - 1] = y - 1; a[j - 1] = x + 1;
    }
    if (!out.atEof()) zero("extra data after the M operations");
    if (a != B) zero("after the operations A != B");
    double P;
    if (mstd == 0) P = (M == 0) ? 100.0 : 0.0;
    else if (M == 0) P = 100.0;
    else {
        double ms = (double)mstd, m = (double)M;
        double Pl = 60.0 * std::max(0.0, (2 * ms - m) / ms);
        if (Pl <= 60) P = Pl; else P = std::min(100.0, 60.0 + std::log(ms / m));
    }
    char b[160]; std::snprintf(b, sizeof b, "valid: M=%lld reference m_std=%lld", M, mstd);
    finish(P, b);
}
