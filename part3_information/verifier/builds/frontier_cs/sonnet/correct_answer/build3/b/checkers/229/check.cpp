// Problem 229: ten range additions, maximise the strict LIS.
#include "common.h"

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll n, x;
    in.nextInt(n); in.nextInt(x);
    vector<ll> t(n + 2, 0);
    for (ll i = 1; i <= n; i++) in.nextInt(t[i]);
    Reader out; load_output(out, argv[2]);
    ll claimed;
    if (!out.nextInt(claimed)) fail("missing LIS length");
    vector<array<ll, 3>> ops;
    while (true) {
        ll l, r, d;
        const char* s; size_t len;
        // peek: is there another token?
        size_t save = out.pos;
        if (!out.token(s, len)) break;
        out.pos = save;
        if (!out.nextInt(l) || !out.nextInt(r) || !out.nextInt(d)) fail("malformed operation line");
        ops.push_back({l, r, d});
        if (ops.size() > 10) fail("more than 10 operations");
    }
    vector<ll> diff(n + 3, 0);
    for (auto& o : ops) {
        ll l = o[0], r = o[1], d = o[2];
        if (l < 1 || r < l || r > n) fail("bad interval");
        if (d < -x || d > x) fail("d out of range");
        diff[l] += d; diff[r + 1] -= d;
    }
    ll run_ = 0;
    vector<ll> tails;
    for (ll i = 1; i <= n; i++) {
        run_ += diff[i];
        ll v = t[i] + run_;
        auto it = lower_bound(tails.begin(), tails.end(), v);   // strict increase
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    ll len = tails.size();
    if (claimed < 0 || claimed > len) fail("claimed length exceeds the real LIS");
    double Plow = 100.0 * (double)len / (double)n;
    double P;
    if (Plow <= 60.0) P = Plow;
    else P = min(100.0, 60.0 + log((double)len / (0.6 * (double)n)));
    printf("ops=%zu claimed=%lld actual=%lld\n", ops.size(), claimed, len);
    emit_points(P);
}
CHECKER_MAIN(run)
