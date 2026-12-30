// Shared helpers for the checkers (copied next to each check.cpp).
// Streaming token reader (never loads the whole contestant file), strict number parsing,
// and the POINTS output convention.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include <cstdint>
#include <climits>

typedef long long ll;

static void emit_points(double p) {
    if (!(p == p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    fflush(stdout);
}
[[noreturn]] static void reject(const char* why) {
    printf("INVALID: %s\n", why);
    emit_points(0);
    exit(0);
}
[[noreturn]] static void finish(double p, const char* note = nullptr) {
    if (note) printf("%s\n", note);
    emit_points(p);
    exit(0);
}

// Streaming whitespace-separated token reader over a FILE*.
struct Tok {
    FILE* f;
    static const size_t BUFSZ = 1 << 16;
    unsigned char buf[BUFSZ];
    size_t pos = 0, len = 0;
    bool eof = false;
    char tok[128];
    explicit Tok(FILE* ff) : f(ff) {}
    int getc_() {
        if (pos == len) {
            if (eof) return -1;
            len = fread(buf, 1, BUFSZ, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return buf[pos++];
    }
    // returns false at EOF.  A token longer than 100 chars is returned truncated with
    // tooLong=true (callers treat it as malformed).
    bool tooLong = false;
    bool next() {
        int c;
        do { c = getc_(); } while (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f');
        if (c < 0) return false;
        size_t k = 0;
        tooLong = false;
        while (c >= 0 && !(c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) {
            if (k < 100) tok[k++] = (char)c; else tooLong = true;
            c = getc_();
        }
        tok[k] = 0;
        return true;
    }
    bool atEOF() { // true if only whitespace remains
        int c;
        do { c = getc_(); } while (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f');
        if (c < 0) return true;
        pos--; // push back (c came from the buffer)
        return false;
    }
};

// strict integer: [+-]?digits, at most 18 digits
static bool parse_ll(const char* s, ll& out) {
    const char* p = s;
    bool neg = false;
    if (*p == '+' || *p == '-') { neg = (*p == '-'); p++; }
    if (!*p) return false;
    int nd = 0;
    ll v = 0;
    for (; *p; p++) {
        if (*p < '0' || *p > '9') return false;
        if (++nd > 18) return false;
        v = v * 10 + (*p - '0');
    }
    out = neg ? -v : v;
    return true;
}
// real number in plain/scientific notation; rejects nan/inf/hex
static bool parse_double(const char* s, double& out) {
    if (!*s) return false;
    for (const char* p = s; *p; p++) {
        char c = *p;
        if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
    }
    char* end = nullptr;
    double v = strtod(s, &end);
    if (end == s || *end) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// read a whole (trusted, small) file as tokens
static std::vector<std::string> read_all_tokens(const char* path) {
    std::vector<std::string> v;
    FILE* f = fopen(path, "rb");
    if (!f) return v;
    Tok t(f);
    while (t.next()) v.push_back(t.tok);
    fclose(f);
    return v;
}
