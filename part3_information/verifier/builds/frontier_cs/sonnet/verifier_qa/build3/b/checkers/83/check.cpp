// Problem 83 - completely multiplicative +-1 function with small prefix sums
// ref file: one integer R (max |prefix sum| of the stored comparison function; 7).
#include "common.h"
#include "table.h"

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\n"); print_points(0); return 0; }
    vector<ll> in;
    if (!readInputInts(argv[1], in) || in.empty()) finishMsg(0, "bad input file");
    ll n = in[0];
    if (n < 1 || n > 20000000) finishMsg(0, "unsupported n");

    ll R = -1;
    for (auto& c : refCandidates(argv[1], argc > 3 ? argv[3] : nullptr, TABLE, sizeof(TABLE) / sizeof(TABLE[0]))) {
        ll v;
        if (!c.empty() && parseLL(c[0], v) && v > 0 && v < 1000000) { R = v; break; }
    }
    if (R < 0) finishMsg(0, "no usable reference value");

    TokenReader tr(argv[2]);
    if (!tr.ok()) INVALID("cannot open output");
    vector<signed char> f(n + 1, 0);
    for (ll i = 1; i <= n; i++) {
        ll v;
        int s = readInt(tr, -1, 1, v);
        if (s != RD_OK || v == 0) INVALID("f(%lld): %s", i, s == RD_OK ? "must be +-1" : rname(s));
        f[i] = (signed char)v;
    }
    if (!tr.onlyWsLeft()) INVALID("extra content after the n values");

    // complete multiplicativity: f(1)=1 and f(i)=f(spf(i))*f(i/spf(i)) for every i>=2
    if (f[1] != 1) INVALID("f(1) must be 1");
    vector<int> spf(n + 1, 0);
    vector<int> primes;
    for (ll i = 2; i <= n; i++) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (ll)p * i > n) break;
            spf[p * i] = p;
        }
    }
    for (ll i = 2; i <= n; i++) {
        ll p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) INVALID("not completely multiplicative at %lld", i);
    }
    ll cur = 0, M = 0;
    for (ll i = 1; i <= n; i++) {
        cur += f[i];
        M = max(M, llabs(cur));
    }
    // valid function always has M>=1
    double P;
    if (M <= 0) P = 100.0;
    else {
        long double L = 60.0L * R / M;
        P = (L <= 60.0L) ? (double)L : (double)min<long double>(100.0L, 60.0L + logl((long double)R / M));
    }
    finishMsg(P, "valid: M=%lld R=%lld", M, R);
}
