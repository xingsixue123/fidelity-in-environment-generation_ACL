// Problem 27 - rectangle-free point sets in an n x m grid. No reference file needed.
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    vector<ll> in;
    if (!readInputInts(argv[1], in) || in.size() < 2) finishMsg(0, "bad input file");
    ll n = in[0], m = in[1];
    ll nm = n * m;

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    ll k;
    int s = readInt(tr, 0, nm, k);
    if (s != RD_OK) INVALID("k: %s", rname(s));
    vector<unsigned char> used((size_t)nm, 0);
    vector<int> rr(k), cc(k);
    for (ll i = 0; i < k; i++) {
        ll r, c;
        s = readInt(tr, 1, n, r);
        if (s != RD_OK) INVALID("point %lld row: %s", i + 1, rname(s));
        s = readInt(tr, 1, m, c);
        if (s != RD_OK) INVALID("point %lld column: %s", i + 1, rname(s));
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) INVALID("point (%lld,%lld) listed twice", r, c);
        used[id] = 1;
        rr[i] = (int)(r - 1);
        cc[i] = (int)(c - 1);
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the k points");

    // rectangle <=> two lines of the long dimension share two positions of the short dimension.
    // Group points by the long-dimension index; every pair of short-dimension indices inside a group
    // may occur only once overall (at most C(d,2) pairs, d<=316, so this is cheap and exits early).
    bool rowsShort = (n <= m);
    ll d = rowsShort ? n : m, lines = rowsShort ? m : n;
    vector<int> cnt(lines + 1, 0);
    for (ll i = 0; i < k; i++) cnt[(rowsShort ? cc[i] : rr[i]) + 1]++;
    for (ll i = 0; i < lines; i++) cnt[i + 1] += cnt[i];
    vector<int> pos(cnt.begin(), cnt.end() - 1), items(k);
    for (ll i = 0; i < k; i++) {
        int line = rowsShort ? cc[i] : rr[i];
        items[pos[line]++] = rowsShort ? rr[i] : cc[i];
    }
    vector<unsigned char> seen((size_t)(d * d), 0);
    for (ll l = 0; l < lines; l++) {
        for (int a = cnt[l]; a < cnt[l + 1]; a++)
            for (int b = a + 1; b < cnt[l + 1]; b++) {
                int u = items[a], v = items[b];
                if (u > v) swap(u, v);
                size_t id = (size_t)u * d + v;
                if (seen[id]) INVALID("axis-parallel rectangle found");
                seen[id] = 1;
            }
    }

    // exact integer square roots (n*n*m <= 1e10)
    auto isq = [](ll v) { ll r = (ll)sqrtl((ld)v); while (r * r > v) r--; while ((r + 1) * (r + 1) <= v) r++; return r; };
    ll U1 = m + isq(n * n * m), U2 = n + isq(m * m * n);
    ll U = min(min(U1, U2), nm);
    if (U <= 0) finishMsg(0, "bad U");
    long double a = 0.9L * U;
    long double Lx = 100.0L * min<long double>(1.0L, max<long double>(0.0L, (long double)k / (1.5L * U)));
    double P;
    if (k <= 0) P = 0;
    else if (Lx <= 60.0L) P = (double)Lx;
    else P = (double)min<long double>(100.0L, 60.0L + logl((long double)k / a));
    finishMsg(P, "valid: K=%lld U=%lld", k, U);
}
