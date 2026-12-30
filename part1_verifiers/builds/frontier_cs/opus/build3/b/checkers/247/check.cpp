// Checker for problem 247 (A_i <- A_j - 1, A_j <- A_i + 1).
// Usage: check <input> <contestant output> <reference file>
// Reference file: one integer m_std (op count of the reference solver), -1 if the instance is infeasible.
// Feasibility itself is decided here by the exact rule (verified by brute force):
//   N >= 3: feasible iff sum(A) == sum(B);  N == 2: feasible iff B == A or B == (A2-1, A1+1).
#include "checklib.h"
#include <bits/stdc++.h>
using namespace std;

static uint64_t fnv1a(const char* path) {
    FILE* f = fopen(path, "rb"); if (!f) return 0;
    uint64_t h = 1469598103934665603ULL; static char buf[1 << 16]; size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) for (size_t i = 0; i < n; i++) { h ^= (unsigned char)buf[i]; h *= 1099511628211ULL; }
    fclose(f); return h;
}
struct Emb { uint64_t hash; long long mstd; };
static const Emb EMB[] = {
#include "ref_table.inc"
};
static const long long MAX_OPS = 10000000;  // larger M is rejected (it would score 0 anyway)

int main(int argc, char** argv) {
    if (argc < 4) chk::finish(0, "usage: check <input> <output> <reference>");
    chk::Reader in; if (!in.open(argv[1], false)) chk::finish(0, "INTERNAL ERROR: cannot open input");
    int N = (int)in.readInt(2, 1000000, "N");
    vector<long long> A(N), B(N);
    for (auto& x : A) x = in.readInt(-1000000000, 1000000000, "A_i");
    for (auto& x : B) x = in.readInt(-1000000000, 1000000000, "B_i");
    bool feasible;
    if (N >= 3) feasible = accumulate(A.begin(), A.end(), 0LL) == accumulate(B.begin(), B.end(), 0LL);
    else feasible = (A == B) || (B[0] == A[1] - 1 && B[1] == A[0] + 1);

    // reference
    long long mstd = LLONG_MIN; string refSrc;
    { FILE* rf = fopen(argv[3], "r"); long long v;
      if (rf) { if (fscanf(rf, "%lld", &v) == 1 && v >= -1) { mstd = v; refSrc = "ref file"; } fclose(rf); } }
    if (mstd == LLONG_MIN) { uint64_t h = fnv1a(argv[1]); for (const Emb& e : EMB) if (e.hash == h && e.hash != 0) { mstd = e.mstd; refSrc = "embedded table"; } }
    if (mstd == LLONG_MIN) {
        // cheap fallback (documented): sorted-matching EMD/2 + number of mismatched positions
        if (!feasible) mstd = -1;
        else if (A == B) mstd = 0;
        else {
            vector<long long> sa(A), sb(B); sort(sa.begin(), sa.end()); sort(sb.begin(), sb.end());
            long long emd = 0; for (int i = 0; i < N; i++) emd += llabs(sa[i] - sb[i]);
            long long mis = 0; for (int i = 0; i < N; i++) mis += (A[i] != B[i]);
            mstd = max(1LL, emd / 2 + mis);
        }
        refSrc = "computed fallback";
    }
    if (feasible && mstd < 0) chk::finish(0, "INTERNAL ERROR: reference says infeasible but the instance is feasible");

    chk::Reader out; out.open(argv[2], true);
    string ans; bool tl = false;
    if (!out.token(ans, 16, &tl)) chk::invalid("empty output");
    string low = ans; for (char& c : low) c = (char)tolower((unsigned char)c);
    if (tl || (low != "yes" && low != "no")) chk::invalid("first token must be Yes or No, got '" + ans + "'");
    if (low == "no") {
        out.expectEof();
        if (!feasible) chk::finish(100.0, "OK: correct No");
        chk::invalid("answered No but the goal is achievable");
    }
    if (!feasible) chk::invalid("answered Yes but the goal is not achievable");
    long long m = out.readInt(0, LLONG_MAX, "M");
    if (m > MAX_OPS) chk::invalid(chk::fmt("M=%lld exceeds the checker limit %lld (would score 0 anyway)", m, MAX_OPS));
    vector<long long> cur(A);
    for (long long k = 0; k < m; k++) {
        long long i = out.readInt(1, N, "i"), j = out.readInt(1, N, "j");
        if (i >= j) chk::invalid(chk::fmt("operation %lld: need i < j, got %lld %lld", k + 1, i, j));
        long long ai = cur[i - 1], aj = cur[j - 1];
        cur[i - 1] = aj - 1; cur[j - 1] = ai + 1;
    }
    out.expectEof();
    for (int p = 0; p < N; p++) if (cur[p] != B[p]) chk::invalid(chk::fmt("after %lld operations A_%d = %lld but B_%d = %lld", m, p + 1, cur[p], p + 1, B[p]));

    double P;
    if (mstd == 0) P = (m == 0) ? 100.0 : 0.0;
    else if (m == 0) P = 100.0;
    else {
        double Plow = 60.0 * max(0.0, (double)(2 * mstd - m) / (double)mstd);
        P = chk::bandScore(Plow, (double)mstd / (double)m);
    }
    chk::finish(P, chk::fmt("OK: M=%lld m_std=%lld (%s)", m, mstd, refSrc.c_str()));
}
