// Shared helpers for all checkers (copied next to each check.cpp).
#pragma once
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef unsigned long long ull;

static const size_t MAX_FILE = 96u << 20;   // contestant output larger than this is rejected

static void emit_points(double p) {
    if (!(p == p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    fflush(stdout);
}
[[noreturn]] static void fail(const string& why) {
    printf("INVALID: %s\n", why.c_str());
    emit_points(0);
    exit(0);
}

struct Reader {
    string buf;
    size_t pos = 0;
    bool tooBig = false;
    bool load(const char* path, size_t cap = MAX_FILE) {
        FILE* f = fopen(path, "rb");
        if (!f) return false;
        char tmp[1 << 16];
        size_t r;
        while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) {
            if (buf.size() + r > cap) { tooBig = true; break; }
            buf.append(tmp, r);
        }
        fclose(f);
        return true;
    }
    static bool isws(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v'; }
    // next whitespace-delimited token; returns false at end
    bool token(const char*& s, size_t& len) {
        while (pos < buf.size() && isws(buf[pos])) pos++;
        if (pos >= buf.size()) return false;
        size_t st = pos;
        while (pos < buf.size() && !isws(buf[pos])) pos++;
        s = buf.data() + st; len = pos - st;
        return true;
    }
    bool atEnd() {
        while (pos < buf.size() && isws(buf[pos])) pos++;
        return pos >= buf.size();
    }
    // strict integer: [+-]?digits, at most 18 digits
    bool nextInt(ll& v) {
        const char* s; size_t len;
        if (!token(s, len)) return false;
        size_t i = 0; bool neg = false;
        if (s[0] == '+' || s[0] == '-') { neg = s[0] == '-'; i = 1; }
        if (i >= len || len - i > 18) return false;
        ll r = 0;
        for (; i < len; i++) {
            if (s[i] < '0' || s[i] > '9') return false;
            r = r * 10 + (s[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // finite real number (C strtod syntax) consuming the whole token
    bool nextDouble(double& v) {
        const char* s; size_t len;
        if (!token(s, len)) return false;
        if (len > 400) return false;
        char tmp[408];
        memcpy(tmp, s, len); tmp[len] = 0;
        char* end = nullptr;
        errno = 0;
        double d = strtod(tmp, &end);
        if (end != tmp + len) return false;
        if (!std::isfinite(d)) return false;
        v = d;
        return true;
    }
    // case-insensitive word compare of a token
    bool nextWord(string& w) {
        const char* s; size_t len;
        if (!token(s, len)) return false;
        w.assign(s, len);
        return true;
    }
};

// Read a trusted input file or abort (internal error -> no points would be meaningless, so die loudly)
static void must_load(Reader& r, const char* path) {
    if (!r.load(path, (size_t)1 << 30)) { fprintf(stderr, "cannot read %s\n", path); printf("INTERNAL ERROR\n"); emit_points(0); exit(0); }
}
static bool load_output(Reader& r, const char* path) {
    if (!r.load(path)) fail("cannot open output");
    if (r.tooBig) fail("output too large");
    return true;
}

// generic wrapper: run body, convert exceptions into 0 points
#define CHECKER_MAIN(body) \
    int main(int argc, char** argv) { \
        if (argc < 3) { printf("usage: check input output [ref]\n"); emit_points(0); return 0; } \
        try { body(argc, argv); } \
        catch (const std::bad_alloc&) { printf("INVALID: out of memory\n"); emit_points(0); } \
        catch (...) { printf("INVALID: exception\n"); emit_points(0); } \
        return 0; }

// reference file: whitespace separated tokens; may be missing/empty
static string read_small_file(const char* path) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char tmp[4096]; size_t r;
    while ((r = fread(tmp, 1, sizeof tmp, f)) > 0 && s.size() < (1u << 20)) s.append(tmp, r);
    fclose(f);
    return s;
}

// "maximisation" score used by several problems: K achieved, R reference (>0)
static double score_max_ratio(double K, double R) {
    if (!(K > 0) || !(R > 0)) return 0;
    double Plow = 60.0 * K / R;
    if (Plow <= 60.0) return max(0.0, Plow);
    return min(100.0, 60.0 + log(K / R));
}
// "minimisation" score: value V achieved, reference a, lower-band expression Plow
static double score_min_ratio(double V, double a, double Plow) {
    if (Plow <= 60.0) return max(0.0, Plow);
    return min(100.0, 60.0 + log(a / V));
}
