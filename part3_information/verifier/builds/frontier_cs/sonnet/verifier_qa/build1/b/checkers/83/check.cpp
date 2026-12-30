// Problem 83: completely multiplicative +-1 function on 1..n, minimise max |prefix sum|.
#include "common.h"
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FileTokens in;
    long long n;
    if (!in.load(argv[1]) || !in.ll(n) || n < 1 || n > 20000000) finish(0, "bad input file");
    double R = 7.0;                                    // stored comparison value (owner: R = 7)
    if (argc >= 4) {
        FileTokens ref;
        double r;
        if (ref.load(argv[3]) && ref.dbl(r) && r >= 1) R = r;
    }
    Out out(argv[2]);
    if (!out.f) invalid("cannot open output");
    vector<signed char> f((size_t)n + 1, 0);
    for (long long i = 1; i <= n; i++) {
        if (out.next(8) != 1) invalid("missing/overlong token");
        if (out.tl == 1 && out.tok[0] == '1') f[(size_t)i] = 1;
        else if (out.tl == 2 && out.tok[0] == '-' && out.tok[1] == '1') f[(size_t)i] = -1;
        else invalid("value is not 1 or -1");
    }
    if (!out.onlyWhitespaceLeft()) invalid("trailing content after n values");
    if (f[1] != 1) invalid("f(1) must be 1");
    // complete multiplicativity: f(i) = f(spf(i)) * f(i/spf(i)) for every i >= 2
    vector<int> spf((size_t)n + 1, 0);
    for (long long i = 2; i <= n; i++) {
        if (spf[(size_t)i] == 0) {
            for (long long j = i; j <= n; j += i)
                if (spf[(size_t)j] == 0) spf[(size_t)j] = (int)i;
        }
    }
    for (long long i = 2; i <= n; i++) {
        long long p = spf[(size_t)i];
        if (f[(size_t)i] != f[(size_t)p] * f[(size_t)(i / p)]) invalid("not completely multiplicative");
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        s += f[(size_t)i];
        M = max(M, s < 0 ? -s : s);
    }
    double x = (double)M;
    double P = scoreMinInv(x, R);
    char msg[200];
    snprintf(msg, sizeof msg, "valid M=%lld R=%g", M, R);
    finish(P, msg);
}
