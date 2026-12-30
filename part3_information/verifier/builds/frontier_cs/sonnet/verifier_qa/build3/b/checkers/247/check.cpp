// Problem 247 - A_i <- A_j-1, A_j <- A_i+1 operations.
// ref file: "NO" for an impossible instance, otherwise the integer m_std (stored reference operation count).
#include "common.h"
#include "table.h"

static bool ieq(const char* a, const char* b) {
    for (; *a && *b; a++, b++)
        if (tolower((unsigned char)*a) != tolower((unsigned char)*b)) return false;
    return !*a && !*b;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    vector<ll> in;
    if (!readInputInts(argv[1], in) || in.empty()) finishMsg(0, "bad input file");
    ll N = in[0];
    if (N < 2 || (ll)in.size() < 1 + 2 * N) finishMsg(0, "bad input file");
    vector<ll> A(in.begin() + 1, in.begin() + 1 + N), B(in.begin() + 1 + N, in.begin() + 1 + 2 * N);

    bool possible = true;
    ll mstd = -1;
    bool haveRef = false;
    for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
        if (c.empty()) continue;
        ll v;
        if (ieq(c[0].c_str(), "NO")) { possible = false; haveRef = true; break; }
        if (parseLL(c[0], v) && v >= 0) { possible = true; mstd = v; haveRef = true; break; }
    }
    if (!haveRef) finishMsg(0, "no usable reference value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    char b[64];
    size_t n;
    int st = tr.token(b, sizeof b, n);
    if (st != 0) INVALID("missing Yes/No");
    bool yes;
    if (ieq(b, "yes")) yes = true;
    else if (ieq(b, "no")) yes = false;
    else INVALID("first token must be Yes or No");

    if (!yes) {
        if (!tr.onlyWsLeft()) INVALID("extra content after No");
        if (!possible) finishMsg(100.0, "correct No");
        finishMsg(0.0, "wrong answer: the instance is feasible");
    }
    if (!possible) finishMsg(0.0, "wrong answer: the instance is impossible");

    ll M;
    int s = readInt(tr, 0, (ll)4e18, M);
    if (s != RD_OK) INVALID("M: %s", rname(s));
    // m >= 2*m_std always scores 0 (valid or not), so there is no need to read arbitrarily long lists.
    if (mstd > 0 && M >= 2 * mstd) finishMsg(0.0, "too many operations: m=%lld >= 2*m_std=%lld", M, 2 * mstd);
    if (mstd == 0 && M > 0) finishMsg(0.0, "m_std=0 and m>0");
    for (ll k = 0; k < M; k++) {
        ll i, j;
        s = readInt(tr, 1, N, i);
        if (s != RD_OK) INVALID("op %lld i: %s", k + 1, rname(s));
        s = readInt(tr, 1, N, j);
        if (s != RD_OK) INVALID("op %lld j: %s", k + 1, rname(s));
        if (!(i < j)) INVALID("op %lld needs i<j", k + 1);
        ll ai = A[i - 1], aj = A[j - 1];
        A[i - 1] = aj - 1;
        A[j - 1] = ai + 1;
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the M operations");
    if (A != B) INVALID("final sequence differs from B");

    double P;
    if (M == 0) P = 100.0;
    else if (mstd == 0) P = 0.0;
    else {
        long double Pl = 60.0L * max<long double>(0.0L, (long double)(2 * mstd - M) / mstd);
        if (Pl <= 60.0L) P = (double)Pl;
        else P = (double)min<long double>(100.0L, 60.0L + logl((long double)mstd / M));
    }
    finishMsg(P, "valid: m=%lld m_std=%lld", M, mstd);
}
