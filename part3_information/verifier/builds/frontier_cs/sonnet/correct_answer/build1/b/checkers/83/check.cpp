// Checker for problem 83: completely multiplicative f:{1..n}->{+1,-1}, minimise max_k |sum_{i<=k} f(i)|.
#include "tok.h"
#include <vector>
#include <algorithm>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    exit(0);
}
static void bad(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) { printf("cannot open input\n"); finish(0); }
    long long n;
    if (fscanf(fi, "%lld", &n) != 1 || n < 1 || n > 50000000) { printf("bad input\n"); finish(0); }
    fclose(fi);
    // reference R = max abs prefix sum of the stored comparison function
    long long R = 0;
    if (argc >= 4) {
        FILE* fr = fopen(argv[3], "r");
        if (fr) { long long v; if (fscanf(fr, "%lld", &v) == 1) R = v; fclose(fr); }
    }
    if (R < 1) R = 13;  // fallback: lambda_3 (character mod 3, f(3)=1) has max prefix sum 13 for n=10^6
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) bad("cannot open output");
    Tok tk(fo);
    string s;
    vector<signed char> f(n + 1, 0);
    for (long long i = 1; i <= n; i++) {
        long long v;
        if (!tk.next(s, 8) || !parse_ll(s, v)) bad("missing / non-integer value");
        if (v != 1 && v != -1) bad("value is not +1/-1");
        f[i] = (signed char)v;
    }
    if (tk.has_more()) bad("extra tokens after n values");
    if (f[1] != 1) bad("f(1) must be 1");
    // smallest prime factor sieve (linear)
    vector<int> spf(n + 1, 0), primes;
    for (long long i = 2; i <= n; i++) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            long long x = (long long)p * i;
            if (p > spf[i] || x > n) break;
            spf[x] = p;
        }
    }
    for (long long i = 2; i <= n; i++) {
        int p = spf[i];
        if (f[i] != f[p] * f[i / p]) bad("not completely multiplicative");
    }
    long long sum = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        sum += f[i];
        M = max(M, llabs(sum));
    }
    long double x = (long double)M, Rr = (long double)R, L = 60.0L * Rr / x, P;
    if (L <= 60.0L) P = L;
    else P = min((long double)100, 60.0L + logl(Rr / x));
    printf("M=%lld R=%lld\n", M, R);
    finish((double)P);
}
