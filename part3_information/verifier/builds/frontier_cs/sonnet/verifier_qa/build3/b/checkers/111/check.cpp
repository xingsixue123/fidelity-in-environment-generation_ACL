// Problem 111 - Distinct Pairwise XOR Set
// ref file: one integer R (size of the stored, validated reference set).
#include "common.h"
#include "table.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    vector<ll> in;
    if (!readInputInts(argv[1], in) || in.empty()) finishMsg(0, "bad input file");
    ll n = in[0];

    ll R = -1;
    for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
        ll v;
        if (!c.empty() && parseLL(c[0], v) && v > 0 && v < 1000000) { R = v; break; }
    }
    if (R < 0) finishMsg(0, "no usable reference value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    ll m;
    int s = readInt(tr, 0, n, m);                    // a set of distinct numbers of [1,n] has at most n elements
    if (s != RD_OK) INVALID("size m: %s", rname(s));

    int bits = 1;
    while ((1LL << bits) <= n) bits++;
    vector<unsigned char> used((size_t)n + 1, 0);
    vector<unsigned char> seenXor((size_t)1 << bits, 0);
    vector<int> el;
    el.reserve((size_t)min<ll>(m, 8000));
    for (ll i = 0; i < m; i++) {
        ll a;
        s = readInt(tr, 1, n, a);
        if (s != RD_OK) INVALID("element %lld: %s", i + 1, rname(s));
        if (used[a]) INVALID("element %lld repeated", a);
        used[a] = 1;
        for (int b : el) {
            int x = (int)a ^ b;
            if (seenXor[x]) INVALID("two pairs share the xor value %d", x);
            seenXor[x] = 1;
        }
        el.push_back((int)a);
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the m elements");

    double P = scoreMax((double)m, (double)R);
    finishMsg(P, "valid: X=%lld R=%lld", m, R);
}
