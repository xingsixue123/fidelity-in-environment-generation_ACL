// Problem 83: completely multiplicative +-1 function with small max prefix sum. Usage: check <input> <output> <ref>
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long n;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 20000000) finish(0, "bad input file");
        fclose(f);
    }
    long long R = 0;
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt)) { long long v; if (parseInt(rt[0], v) && v > 0) R = v; }
    }
    // smallest prime factors (linear sieve)
    vector<int> spf(n + 1, 0), primes;
    for (long long i = 2; i <= n; ++i) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (long long)p * i > n) break;
            spf[p * i] = p;
        }
    }
    if (R <= 0) {   // fallback: Borwein-Choi-Coons function (p/3), f(3)=+1
        vector<signed char> g(n + 1, 1);
        long long s = 0, mx = 0;
        for (long long i = 1; i <= n; ++i) {
            if (i > 1) {
                int p = spf[i];
                int fp = (p == 3) ? 1 : (p % 3 == 1 ? 1 : -1);
                g[i] = (signed char)(fp * g[i / p]);
            }
            s += g[i]; mx = max(mx, llabs(s));
        }
        R = mx;
    }
    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    vector<signed char> f(n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v;
        if (!tk.next(t)) fail("fewer than n values");
        if (!parseInt(t, v)) fail("non-integer value");
        if (v != 1 && v != -1) fail("value is not +-1");
        f[i] = (signed char)v;
    }
    if (!tk.atEnd()) fail("extra tokens after n values");
    if (f[1] != 1) fail("f(1) must be 1");
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; ++i) {
        if (i > 1) {
            int p = spf[i];
            if (f[i] != f[p] * f[i / p]) fail("not completely multiplicative");
        }
        s += f[i];
        M = max(M, llabs(s));
    }
    // (Complete multiplicativity f(xy)=f(x)f(y) for all xy<=n follows from the spf recursion.)
    double L = 60.0 * (double)R / (double)M;
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log((double)R / (double)M));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: M=%lld R=%lld", M, R);
    finish(P, msg);
}
