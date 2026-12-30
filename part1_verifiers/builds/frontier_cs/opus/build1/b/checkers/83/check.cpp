// Checker for problem 83: completely multiplicative f with |f| = 1 on 1..n,
// minimise M = max_k |f(1)+...+f(k)|.
// Reference file: first token "F", then a string of n characters '+'/'-'
// giving the stored comparison function f(1..n). R is computed from it here
// (after validating it). If the file is missing/invalid, the fallback is the
// value recorded for the official n (FALLBACK_R) or, for other n, the
// character-like function f(3) = -1, f(p) = (p/3) otherwise.
#include "common.h"
#include <algorithm>
using namespace chk;

static const long long FALLBACK_N = 1000000;
#include "fallback.h"  // defines FALLBACK_R

static std::vector<int> sieve(int n) {
    std::vector<int> spf(n + 1, 0);
    for (int i = 2; i <= n; i++)
        if (!spf[i])
            for (long long j = i; j <= n; j += i)
                if (!spf[j]) spf[j] = i;
    return spf;
}
// returns M, or -1 if f is not completely multiplicative with f(1)=1
static long long evalF(const std::vector<signed char>& f, const std::vector<int>& spf, int n) {
    if (f[1] != 1) return -1;
    for (int i = 2; i <= n; i++) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p]) return -1;
    }
    long long s = 0, M = 0;
    for (int i = 1; i <= n; i++) {
        s += f[i];
        M = std::max(M, s < 0 ? -s : s);
    }
    return M;
}

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 20000000)) zero("bad input");
    }
    std::vector<int> spf = sieve((int)n);
    std::vector<signed char> f(n + 1, 0);

    long long R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string key, s;
        if (rf.opened() && rf.token(key) && key == "F" && rf.token(s, (size_t)n + 1) && (long long)s.size() == n) {
            bool ok = true;
            for (long long i = 0; i < n && ok; i++) {
                if (s[i] == '+') f[i + 1] = 1;
                else if (s[i] == '-') f[i + 1] = -1;
                else ok = false;
            }
            if (ok) R = evalF(f, spf, (int)n);
        }
    }
    if (R < 0 && n == FALLBACK_N) R = FALLBACK_R;
    if (R < 0) {  // character-like function modulo 3 with f(3) = -1
        f[1] = 1;
        for (int i = 2; i <= n; i++) {
            int p = spf[i];
            if (p == i) f[i] = (p == 3) ? -1 : (p % 3 == 1 ? 1 : -1);
            else f[i] = f[p] * f[i / p];
        }
        R = evalF(f, spf, (int)n);
    }
    if (R <= 0) zero("internal error: no reference");

    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    for (long long i = 1; i <= n; i++) {
        long long v;
        if (!out.readInt(v, -1, 1) || v == 0) {
            char msg[128];
            snprintf(msg, sizeof msg, "f(%lld) missing or not in {1,-1}", i);
            zero(msg);
        }
        f[i] = (signed char)v;
    }
    long long M = evalF(f, spf, (int)n);
    if (M < 0) zero("f is not completely multiplicative (or f(1) != 1)");
    double x = (double)M, a = (double)R, P;
    if (M == 0) P = 100.0;
    else {
        double L = 60.0 * a / x;
        P = (L <= 60.0) ? L : std::min(100.0, 60.0 + std::log(a / x));
    }
    char msg[160];
    snprintf(msg, sizeof msg, "OK M=%lld R=%lld", M, R);
    finish(P, msg);
}
