// Problem 83: completely multiplicative +-1 function on 1..n, minimise max |prefix sum|.
// Reference R = max |prefix sum| of the stored comparison function (ref file, first token).  Fallback when no
// ref file is given: the value of the classical function f(p)=(p/3), f(3)=1.
#include "common.h"

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n; in.nextInt(n);
    if (n < 1 || n > 50000000) { printf("bad n\n"); emit_points(0); return; }
    Reader out; load_output(out, argv[2]);
    vector<signed char> f(n + 1, 0);
    for (ll i = 1; i <= n; i++) {
        const char* s; size_t len;
        if (!out.token(s, len)) fail("fewer than n values");
        // accept 1, +1, -1 (no other spellings)
        if (len == 1 && s[0] == '1') f[i] = 1;
        else if (len == 2 && s[0] == '-' && s[1] == '1') f[i] = -1;
        else if (len == 2 && s[0] == '+' && s[1] == '1') f[i] = 1;
        else fail("value is not +1/-1");
    }
    if (!out.atEnd()) fail("extra tokens after n values");
    if (f[1] != 1) fail("f(1) must be 1");
    // smallest prime factor sieve (linear)
    vector<int> spf(n + 1, 0), primes;
    for (ll i = 2; i <= n; i++) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (ll)p * i > n) break;
            spf[p * i] = p;
        }
    }
    for (ll m = 2; m <= n; m++) {
        int p = spf[m];
        if (f[m] != f[p] * f[m / p]) fail("not completely multiplicative");
    }
    ll cur = 0, M = 0;
    for (ll i = 1; i <= n; i++) { cur += f[i]; M = max(M, llabs(cur)); }
    ll R = 0;
    if (argc > 3) R = atoll(read_small_file(argv[3]).c_str());
    if (R <= 0) {
        // fallback: lambda_3
        ll c = 0, mx = 0;
        for (ll i = 1; i <= n; i++) {
            ll t = i; while (t % 3 == 0) t /= 3;
            c += (t % 3 == 1) ? 1 : -1; mx = max(mx, llabs(c));
        }
        R = max(1LL, mx);
    }
    double x = (double)M, P;
    if (M == 0) P = 100;   // cannot happen for f(1)=1, kept for completeness
    else {
        double L = 60.0 * (double)R / x;
        P = (L <= 60.0) ? L : min(100.0, 60.0 + log((double)R / x));
    }
    printf("n=%lld M=%lld R=%lld\n", n, M, R);
    emit_points(P);
}
CHECKER_MAIN(run)
