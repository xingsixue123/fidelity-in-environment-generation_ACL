// Checker for problem 83 (completely multiplicative +-1 function with small prefix sums).
// usage: check <input> <contestant_output> <reference>
#include "checklib.h"
#include <unordered_map>
using namespace chk;

static uint64_t fnv1a(const char* path) {
    FILE* f = std::fopen(path, "rb");
    if (!f) return 0;
    uint64_t h = 1469598103934665603ULL;
    static unsigned char b[1 << 16];
    size_t n;
    while ((n = std::fread(b, 1, sizeof b, f)) > 0)
        for (size_t i = 0; i < n; ++i) { h ^= b[i]; h *= 1099511628211ULL; }
    std::fclose(f);
    return h;
}
// Fallback reference values (same as ref/<case>.ref), keyed by FNV-1a of the input file.
static const std::unordered_map<uint64_t, long long> kFallback = {
#include "fallback_table.inc"
};

// Max prefix |sum| of the mod-5 function chi_5 with f(5)=1 (a cheap last-resort reference).
static long long mod5Reference(int n) {
    std::vector<signed char> f(n + 1, 1);
    const int chi[5] = {0, 1, -1, -1, 1};
    long long s = 0, best = 0;
    for (int i = 1; i <= n; ++i) {
        int m = i, sign = 1;
        while (m % 5 == 0) m /= 5;
        sign = chi[m % 5];
        s += sign; best = std::max(best, s < 0 ? -s : s);
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "INTERNAL ERROR: usage: check <input> <output> [reference]");
    Reader in;
    if (!in.open(argv[1], false)) finish(0, "INTERNAL ERROR: cannot open input");
    int n = (int)in.readInt(1, 50000000, "n");

    long long R = -1; std::string how;
    if (argc >= 4) {
        Reader rf;
        if (rf.open(argv[3], false) && !rf.seekEof()) {
            std::string t;
            if (rf.token(t, 40)) {
                char* e = nullptr;
                long long v = std::strtoll(t.c_str(), &e, 10);
                if (e && *e == 0 && v > 0) { R = v; how = "ref file"; }
            }
        }
    }
    if (R <= 0) {
        auto it = kFallback.find(fnv1a(argv[1]));
        if (it != kFallback.end()) { R = it->second; how = "embedded table"; }
    }
    if (R <= 0) { R = mod5Reference(n); how = "on-the-fly mod-5 character"; }

    Reader out;
    out.open(argv[2], true);
    std::vector<signed char> f(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        long long v = out.readInt(-1, 1, "f(i)");
        if (v == 0) invalid(fmt("f(%d) = 0, but |f(i)| must be 1", i));
        f[i] = (signed char)v;
    }
    out.expectEof();
    if (f[1] != 1) invalid("f(1) must be 1 for a completely multiplicative function with |f|=1");

    // smallest prime factor sieve
    std::vector<int> spf(n + 1, 0);
    for (int i = 2; i <= n; ++i) {
        if (spf[i] == 0) {
            spf[i] = i;
            if ((long long)i * i <= n)
                for (long long j = (long long)i * i; j <= n; j += i) if (spf[j] == 0) spf[j] = i;
        }
    }
    for (int i = 4; i <= n; ++i) {
        int p = spf[i];
        if (p != i && f[i] != f[p] * f[i / p])
            invalid(fmt("not completely multiplicative: f(%d) != f(%d)*f(%d)", i, p, i / p));
    }
    long long s = 0, Mx = 0;
    for (int i = 1; i <= n; ++i) { s += f[i]; Mx = std::max(Mx, s < 0 ? -s : s); }
    // Mx >= 1 always (f(1)=1).
    double r = (double)R / (double)Mx;
    double P = bandScore(60.0 * r, r);
    finish(P, fmt("OK M=%lld R=%lld (%s)", Mx, R, how.c_str()));
}
