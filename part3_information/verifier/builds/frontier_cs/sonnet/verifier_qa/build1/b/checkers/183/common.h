// Shared helpers for all checkers (copied next to every check.cpp by build.sh).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include <functional>
#include <climits>
#include <cctype>
#include <map>
#include <unistd.h>

// Hard cap on how many bytes of contestant output are consumed (valid outputs are < 25 MB here).
static const unsigned long long OUT_CAP = 256ULL << 20;

// Print final verdict and leave. Last stdout line is always "POINTS <x>".
[[noreturn]] static void finish(double pts, const char* why) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    fprintf(stderr, "%s\n", why);
    printf("%s\n", why);
    printf("POINTS %.10f\n", pts);
    fflush(stdout);
    _exit(0);
}
[[noreturn]] static void invalid(const char* why) { finish(0.0, why); }

// ---------------------------------------------------------------- trusted-file reader (input / reference)
struct FileTokens {
    std::vector<char> d;
    size_t p = 0;
    bool loaded = false;
    bool load(const char* path) {
        FILE* f = fopen(path, "rb");
        if (!f) return false;
        char tmp[1 << 16];
        size_t r;
        while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) d.insert(d.end(), tmp, tmp + r);
        fclose(f);
        loaded = true;
        return true;
    }
    static bool ws(char c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }
    bool tok(const char*& s, size_t& n) {
        while (p < d.size() && ws(d[p])) p++;
        if (p >= d.size()) return false;
        size_t q = p;
        while (q < d.size() && !ws(d[q])) q++;
        s = d.data() + p; n = q - p; p = q;
        return true;
    }
    bool ll(long long& v) {
        const char* s; size_t n;
        if (!tok(s, n)) return false;
        size_t i = 0;
        bool neg = false;
        if (i < n && (s[i] == '-' || s[i] == '+')) { neg = s[i] == '-'; i++; }
        if (i == n || n - i > 18) return false;
        long long x = 0;
        for (; i < n; i++) {
            if (s[i] < '0' || s[i] > '9') return false;
            x = x * 10 + (s[i] - '0');
        }
        v = neg ? -x : x;
        return true;
    }
    bool dbl(double& v) {
        const char* s; size_t n;
        if (!tok(s, n)) return false;
        std::string t(s, n);
        char* e;
        v = strtod(t.c_str(), &e);
        return *e == 0 && std::isfinite(v);
    }
    bool word(std::string& w) {
        const char* s; size_t n;
        if (!tok(s, n)) return false;
        w.assign(s, n);
        return true;
    }
};

// ---------------------------------------------------------------- contestant output reader
// Whitespace-separated token stream. Integers: -?[0-9]+ with no leading zeros, no '+', no "-0".
// Reals: [+-]?(digits[.digits*]|.digits)([eE][+-]?digits)? and finite.
struct Out {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long used = 0;
    bool capHit = false;
    char tok[1100];
    size_t tl = 0;
    explicit Out(const char* path) { f = fopen(path, "rb"); }
    ~Out() { if (f) fclose(f); }
    int rd() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
        }
        if (++used > OUT_CAP) { capHit = true; return -1; }
        return buf[pos++];
    }
    static bool ws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }
    // 1 = token read, 0 = EOF, -1 = error (token too long / size cap)
    int next(size_t maxlen) {
        int c;
        do { c = rd(); } while (c >= 0 && ws(c));
        if (c < 0) return capHit ? -1 : 0;
        tl = 0;
        while (c >= 0 && !ws(c)) {
            if (tl >= maxlen) return -1;
            tok[tl++] = (char)c;
            c = rd();
        }
        if (c < 0 && capHit) return -1;
        tok[tl] = 0;
        return 1;
    }
    // true iff nothing but whitespace remains
    bool onlyWhitespaceLeft() {
        int c;
        do { c = rd(); } while (c >= 0 && ws(c));
        if (capHit) return false;
        return c < 0;
    }
    static bool parseInt(const char* s, size_t n, long long& v) {
        if (n == 0) return false;
        size_t i = 0;
        bool neg = false;
        if (s[0] == '-') { neg = true; i = 1; }
        size_t dgt = n - i;
        if (dgt == 0 || dgt > 18) return false;
        for (size_t k = i; k < n; k++) if (s[k] < '0' || s[k] > '9') return false;
        if (s[i] == '0' && (dgt > 1 || neg)) return false;
        long long x = 0;
        for (size_t k = i; k < n; k++) x = x * 10 + (s[k] - '0');
        v = neg ? -x : x;
        return true;
    }
    bool nextInt(long long& v) {
        if (next(24) != 1) return false;
        return parseInt(tok, tl, v);
    }
    bool nextReal(double& v) {
        if (next(512) != 1) return false;
        size_t i = 0, n = tl;
        if (i < n && (tok[i] == '+' || tok[i] == '-')) i++;
        size_t d1 = 0, d2 = 0;
        while (i < n && tok[i] >= '0' && tok[i] <= '9') { i++; d1++; }
        if (i < n && tok[i] == '.') {
            i++;
            while (i < n && tok[i] >= '0' && tok[i] <= '9') { i++; d2++; }
        }
        if (d1 + d2 == 0) return false;
        if (i < n && (tok[i] == 'e' || tok[i] == 'E')) {
            i++;
            if (i < n && (tok[i] == '+' || tok[i] == '-')) i++;
            size_t ed = 0;
            while (i < n && tok[i] >= '0' && tok[i] <= '9') { i++; ed++; }
            if (ed == 0) return false;
        }
        if (i != n) return false;
        char* e;
        v = strtod(tok, &e);
        if (*e != 0) return false;
        return std::isfinite(v);
    }
    bool tokenIsWord(const char* w) const { return strlen(w) == tl && memcmp(tok, w, tl) == 0; }
};

// ---------------------------------------------------------------- scoring helpers
// maximisation, lower band 60*x/a, log band above:  P = L if L<=60 else min(100, 60+ln(x/a)).
[[maybe_unused]] static double scoreMax(double x, double a) {
    if (!(x > 0) || !(a > 0)) return 0;
    double L = 60.0 * x / a;
    if (L <= 60.0) return L;
    return std::min(100.0, 60.0 + std::log(x / a));
}
// minimisation, lower band 60*a/x, log band above:  P = L if L<=60 else min(100, 60+ln(a/x)).
[[maybe_unused]] static double scoreMinInv(double x, double a) {
    if (!(a > 0)) return 0;
    if (x == 0) return 100;
    if (!(x > 0)) return 0;
    double L = 60.0 * a / x;
    if (L <= 60.0) return L;
    return std::min(100.0, 60.0 + std::log(a / x));
}
