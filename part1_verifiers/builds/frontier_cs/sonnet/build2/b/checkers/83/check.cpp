// Checker for problem 83: completely multiplicative +-1 function, minimize max |prefix sum|.
// usage: check <input> <contestant output> <reference>
// input: n.  output: exactly n integers f(1..n), each 1 or -1, f completely multiplicative.
// reference file: one integer R = max |prefix sum| of the stored comparison function.
// Score: M = max_k |sum_{i<=k} f(i)| (>=1); L = 60*R/M; P = L if L<=60 else min(100, 60+ln(R/M)).
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXFILE = 64u << 20;

static void finish(double p, const char* msg) {
    if (!(p > 0)) p = 0;
    if (p > 100) p = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    exit(0);
}

static bool readFile(const char* path, string& out, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (out.size() + k > cap) { fclose(f); return false; }
        out.append(buf, k);
    }
    fclose(f);
    return true;
}

struct Tok {
    const string& s;
    size_t pos = 0;
    explicit Tok(const string& str) : s(str) {}
    bool next(const char*& b, size_t& len) {
        while (pos < s.size() && isspace((unsigned char)s[pos])) pos++;
        if (pos >= s.size()) return false;
        size_t st = pos;
        while (pos < s.size() && !isspace((unsigned char)s[pos])) pos++;
        b = s.data() + st;
        len = pos - st;
        return true;
    }
};

static bool parseInt(const char* b, size_t len, long long& v) {
    if (len == 0 || len > 19) return false;
    size_t i = 0;
    bool neg = false;
    if (b[0] == '-' || b[0] == '+') { neg = b[0] == '-'; i = 1; }
    if (i >= len) return false;
    unsigned long long x = 0;
    for (; i < len; i++) {
        if (b[i] < '0' || b[i] > '9') return false;
        x = x * 10 + (b[i] - '0');
    }
    if (x > (unsigned long long)LLONG_MAX) return false;
    v = neg ? -(long long)x : (long long)x;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 4) finish(0, "usage");
    string inS, outS, refS;
    if (!readFile(argv[1], inS, 1 << 20)) finish(0, "cannot read input");
    long long n = 0;
    {
        Tok tk(inS);
        const char* b;
        size_t l;
        if (!tk.next(b, l) || !parseInt(b, l, n) || n < 1 || n > 50000000) finish(0, "bad input");
    }
    long long R = 0;
    if (readFile(argv[3], refS, 1 << 20)) {
        Tok tk(refS);
        const char* b;
        size_t l;
        long long v;
        if (tk.next(b, l) && parseInt(b, l, v) && v > 0) R = v;
    }
    if (R <= 0) R = 7;  // fallback (value of a simple 3-adic construction at n=1e6)

    if (!readFile(argv[2], outS, MAXFILE)) finish(0, "output unreadable or too large");
    vector<int8_t> f(n + 1, 0);
    {
        Tok tk(outS);
        const char* b;
        size_t l;
        for (long long i = 1; i <= n; i++) {
            long long v;
            if (!tk.next(b, l)) finish(0, "too few values");
            if (!parseInt(b, l, v) || (v != 1 && v != -1)) finish(0, "value is not +-1");
            f[i] = (int8_t)v;
        }
        if (tk.next(b, l)) finish(0, "extra tokens");
    }
    if (f[1] != 1) finish(0, "f(1) must be 1");
    // linear sieve for smallest prime factor
    vector<int> spf(n + 1, 0), primes;
    for (long long i = 2; i <= n; i++) {
        if (!spf[i]) { spf[i] = (int)i; primes.push_back((int)i); }
        for (int p : primes) {
            if (p > spf[i] || (long long)p * i > n) break;
            spf[(size_t)p * i] = p;
        }
    }
    for (long long i = 2; i <= n; i++) {
        int p = spf[i];
        if (f[i] != f[p] * f[i / p]) {
            char msg[100];
            snprintf(msg, sizeof msg, "not completely multiplicative at %lld", i);
            finish(0, msg);
        }
    }
    long long s = 0, M = 0;
    for (long long i = 1; i <= n; i++) {
        s += f[i];
        M = max(M, llabs(s));
    }
    double L = 60.0 * (double)R / (double)M, P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log((double)R / (double)M));
    char msg[100];
    snprintf(msg, sizeof msg, "M=%lld R=%lld", M, R);
    finish(P, msg);
}
