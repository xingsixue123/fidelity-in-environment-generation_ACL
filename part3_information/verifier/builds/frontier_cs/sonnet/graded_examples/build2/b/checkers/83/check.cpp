// Checker for 83: completely multiplicative +-1 function with small max prefix sum
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    long long n;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld", &n) != 1 || n < 1 || n > 50000000) { printf("bad input\nPOINTS 0\n"); return 0; }
        fclose(f);
    }
    double R = 7;  // comparison value (max |prefix sum| of the stored comparison function)
    if (argc >= 4) {
        FILE* f = fopen(argv[3], "r");
        if (f) {
            double v;
            if (fscanf(f, "%lf", &v) == 1 && v > 0) R = v;
            fclose(f);
        }
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    std::vector<signed char> f(n + 1, 0);
    char b[32];
    for (long long i = 1; i <= n; i++) {
        int r = t.next(b, sizeof b);
        if (r != 1) fail("too few values / malformed token");
        long long v;
        if (!parseLL(b, v)) fail("value is not an integer");
        if (v != 1 && v != -1) fail("value is not +-1");
        f[i] = (signed char)v;
    }
    if (!t.atEof()) fail("extra tokens after n values");
    if (f[1] != 1) fail("f(1) must be 1");
    std::vector<int> spf(n + 1, 0);
    for (long long i = 2; i <= n; i++) {
        if (spf[i] == 0) {
            for (long long j = i; j <= n; j += i)
                if (spf[j] == 0) spf[j] = (int)i;
        }
        int p = spf[i];
        if (f[i] != f[p] * f[i / p]) fail("function is not completely multiplicative");
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        s += f[i];
        M = std::max(M, s < 0 ? -s : s);
    }
    double x = (double)M;
    double L = 60.0 * R / x;
    double P = (L <= 60.0) ? L : std::min(100.0, 60.0 + log(R / x));
    printf("M=%lld R=%g\n", M, R);
    emit(P);
    return 0;
}
