// Problem 183 - Maximum Independent Set
// ref file: one integer R (stored reference independent-set size).
#include "common.h"
#include "table.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    TokenReader inp(argv[1]);
    if (!inp.ok()) finishMsg(0, "bad input file");
    ll N, M;
    if (readInt(inp, 1, 100000000, N) != RD_OK || readInt(inp, 0, 1000000000, M) != RD_OK) finishMsg(0, "bad input header");

    ll R = -1;
    for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
        ll v;
        if (!c.empty() && parseLL(c[0], v) && v > 0 && v <= N) { R = v; break; }
    }
    if (R < 0) finishMsg(0, "no usable reference value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    vector<unsigned char> x(N + 1, 0);
    ll K = 0;
    for (ll i = 1; i <= N; i++) {
        ll v;
        int s = readInt(tr, 0, 1, v);
        if (s != RD_OK) INVALID("line %lld: %s", i, rname(s));
        x[i] = (unsigned char)v;
        K += v;
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the N values");

    for (ll e = 0; e < M; e++) {
        ll u, v;
        if (readInt(inp, 1, N, u) != RD_OK || readInt(inp, 1, N, v) != RD_OK) finishMsg(0, "bad input edge");
        if (u != v && x[u] && x[v]) INVALID("edge %lld-%lld has both ends selected", u, v);
    }
    double P = scoreMax((double)K, (double)R);
    finishMsg(P, "valid: K=%lld R=%lld", K, R);
}
