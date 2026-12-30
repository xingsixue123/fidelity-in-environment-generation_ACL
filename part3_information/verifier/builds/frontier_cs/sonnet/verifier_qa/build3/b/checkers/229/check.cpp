// Problem 229 - LIS after exactly ten range additions. No reference file needed.
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    TokenReader inp(argv[1]);
    if (!inp.ok()) finishMsg(0, "bad input file");
    ll n, X;
    if (readInt(inp, 1, 100000000, n) != RD_OK || readInt(inp, 0, 4000000000LL, X) != RD_OK) finishMsg(0, "bad input header");
    vector<ll> t(n);
    for (ll i = 0; i < n; i++)
        if (readInt(inp, -4000000000LL, 4000000000LL, t[i]) != RD_OK) finishMsg(0, "bad input value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    ll claim;
    int s = readInt(tr, 0, n, claim);
    if (s != RD_OK) INVALID("first line (claimed LIS): %s", rname(s));
    vector<ll> diff(n + 2, 0);
    for (int k = 0; k < 10; k++) {
        ll l, r, d;
        s = readInt(tr, 1, n, l);
        if (s != RD_OK) INVALID("operation %d l: %s", k + 1, rname(s));
        s = readInt(tr, 1, n, r);
        if (s != RD_OK) INVALID("operation %d r: %s", k + 1, rname(s));
        s = readInt(tr, -X, X, d);
        if (s != RD_OK) INVALID("operation %d d: %s", k + 1, rname(s));
        if (l > r) INVALID("operation %d has l>r", k + 1);
        diff[l] += d;
        diff[r + 1] -= d;
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the ten operations");

    ll run = 0;
    vector<ll> tails;
    tails.reserve(n);
    for (ll i = 0; i < n; i++) {
        run += diff[i + 1];
        ll v = t[i] + run;
        auto it = lower_bound(tails.begin(), tails.end(), v);   // strictly increasing subsequence
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    ll len = (ll)tails.size();
    if (claim != len) INVALID("claimed LIS %lld but the true LIS is %lld", claim, len);

    long double Pl = 100.0L * len / n;
    double P;
    if (Pl <= 60.0L) P = (double)Pl;
    else P = (double)min<long double>(100.0L, 60.0L + logl((long double)len / (0.6L * n)));
    finishMsg(P, "valid: len=%lld n=%lld", len, n);
}
