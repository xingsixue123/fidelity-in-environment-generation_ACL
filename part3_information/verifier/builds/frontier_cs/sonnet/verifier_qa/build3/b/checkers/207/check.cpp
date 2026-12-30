// Problem 207 - Efficient Sorting against Jerry.
// ref file: "B H" (baseline and target efficiency values, integers).
#include "common.h"
#include "table.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    TokenReader inp(argv[1]);
    if (!inp.ok()) finishMsg(0, "bad input file");
    ll N, M;
    if (readInt(inp, 1, 100000000, N) != RD_OK) finishMsg(0, "bad input");
    vector<int> S(N);
    for (ll i = 0; i < N; i++) {
        ll v;
        if (readInt(inp, 0, N - 1, v) != RD_OK) finishMsg(0, "bad input");
        S[i] = (int)v;
    }
    if (readInt(inp, 0, 100000000, M) != RD_OK) finishMsg(0, "bad input");
    vector<int> X(M), Y(M);
    for (ll j = 0; j < M; j++) {
        ll a, b;
        if (readInt(inp, 0, N - 1, a) != RD_OK || readInt(inp, 0, N - 1, b) != RD_OK) finishMsg(0, "bad input");
        X[j] = (int)a;
        Y[j] = (int)b;
    }

    long double B = -1, H = -1;
    for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
        ll b, h;
        if (c.size() >= 2 && parseLL(c[0], b) && parseLL(c[1], h) && h > 0 && b > h) { B = b; H = h; break; }
    }
    if (B < 0) finishMsg(0, "no usable reference value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    ll R;
    int s = readInt(tr, 0, M, R);
    if (s != RD_OK) INVALID("R: %s", rname(s));
    unsigned long long sumd = 0;
    for (ll k = 0; k < R; k++) {
        swap(S[X[k]], S[Y[k]]);                         // Jerry
        ll u, v;
        s = readInt(tr, 0, N - 1, u);
        if (s != RD_OK) INVALID("round %lld u: %s", k, rname(s));
        s = readInt(tr, 0, N - 1, v);
        if (s != RD_OK) INVALID("round %lld v: %s", k, rname(s));
        swap(S[u], S[v]);
        sumd += (unsigned long long)(u > v ? u - v : v - u);
    }
    ll Vc;
    s = readInt(tr, 0, (ll)4e18, Vc);
    if (s != RD_OK) INVALID("V: %s", rname(s));
    if (!tr.onlyWsLeft()) INVALID("extra content after V");
    for (ll i = 0; i < N; i++)
        if (S[i] != i) INVALID("array not sorted after %lld rounds", R);
    unsigned __int128 V = (unsigned __int128)R * sumd;
    if (V != (unsigned __int128)Vc) INVALID("printed V does not equal R*sum|u-v|");

    double P;
    if (V == 0) P = 100.0;
    else {
        long double v = (long double)V;
        long double Pl = 60.0L * max<long double>(0.0L, (B - v) / (B - H));
        if (Pl <= 60.0L) P = (double)Pl;
        else P = (double)min<long double>(100.0L, 60.0L + logl(H / v));
    }
    finishMsg(P, "valid: R=%lld V=%lld", R, Vc);
}
