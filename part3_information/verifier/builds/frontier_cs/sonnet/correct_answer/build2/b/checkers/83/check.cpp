// Problem 83: completely multiplicative +-1 function, minimise max |prefix sum|.
// Reference file: a single integer R (max |prefix sum| of the stored comparison function).
#include "common.h"
int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) reject("cannot open input");
    ll n;
    if (fscanf(fi, "%lld", &n) != 1 || n < 1 || n > 20000000) reject("bad input");
    fclose(fi);
    ll R = -1;
    if (argc >= 4) {
        auto v = read_all_tokens(argv[3]);
        if (!v.empty()) parse_ll(v[0].c_str(), R);
    }
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) reject("cannot open output");
    Tok tk(fo);
    std::vector<signed char> f(n + 1, 0);
    for (ll i = 1; i <= n; i++) {
        ll v;
        if (!tk.next() || tk.tooLong || !parse_ll(tk.tok, v)) reject("missing or malformed value");
        if (v != 1 && v != -1) reject("value is not +1/-1");
        f[i] = (signed char)v;
    }
    if (!tk.atEOF()) reject("extra tokens after n values");
    if (f[1] != 1) reject("f(1) must be 1");
    // complete multiplicativity through the smallest prime factor
    std::vector<int> spf(n + 1, 0);
    std::vector<int> primes;
    for (ll i = 2; i <= n; i++) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (ll)p * i > n) break;
            spf[(size_t)(p * i)] = p;
        }
    }
    for (ll i = 2; i <= n; i++) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) {
            printf("f(%lld) != f(%d) f(%lld)\n", i, p, i / p);
            reject("not completely multiplicative");
        }
    }
    ll s = 0, M = 0;
    for (ll i = 1; i <= n; i++) { s += f[i]; M = std::max(M, s < 0 ? -s : s); }
    if (R <= 0) {
        // no usable reference: fall back to the lambda_3 style comparison function computed here
        std::vector<signed char> g(n + 1, 1);
        for (ll i = 2; i <= n; i++) {
            int p = spf[i];
            if (p == i) g[i] = (i == 3) ? 1 : ((i % 3 == 1) ? 1 : -1);
            else g[i] = g[p] * g[i / p];
        }
        ll s2 = 0; R = 0;
        for (ll i = 1; i <= n; i++) { s2 += g[i]; R = std::max(R, s2 < 0 ? -s2 : s2); }
    }
    double P;
    double Lx = 60.0 * (double)R / (double)M;
    if (Lx <= 60.0) P = Lx;
    else P = std::min(100.0, 60.0 + log((double)R / (double)M));
    printf("M=%lld R=%lld\n", M, R);
    finish(P);
}
