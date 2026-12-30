// Small robust streaming token reader shared by the checkers (copied next to each check.cpp).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdint>
#include <string>

struct Tok {
    FILE* f = nullptr;
    static const size_t BS = 1 << 16;
    unsigned char buf[BS];
    size_t pos = 0, len = 0;
    bool eof = false;
    bool opened = false;
    bool open(const char* path) {
        f = fopen(path, "rb");
        opened = (f != nullptr);
        return opened;
    }
    int getc_() {
        if (pos == len) {
            if (eof || !f) return -1;
            len = fread(buf, 1, BS, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return buf[pos++];
    }
    int peekc_() {
        if (pos == len) {
            if (eof || !f) return -1;
            len = fread(buf, 1, BS, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return buf[pos];
    }
    // Reads the next whitespace-delimited token into out (cap bytes incl. NUL).
    // Returns 0 at EOF, 1 on success, 2 if token longer than cap-1 (rest of token is skipped).
    int next(char* out, size_t cap) {
        int c;
        while ((c = getc_()) != -1 && (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) {}
        if (c == -1) return 0;
        size_t n = 0;
        bool over = false;
        while (c != -1 && !(c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) {
            if (n + 1 < cap) out[n++] = (char)c; else over = true;
            c = getc_();
        }
        out[n] = 0;
        return over ? 2 : 1;
    }
    // true if only whitespace remains
    bool atEof() {
        int c;
        while ((c = peekc_()) != -1 && (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) getc_();
        return c == -1;
    }
};

// strict decimal integer parse: [+-]?digits, up to 18 digits.
static inline bool parseLL(const char* s, long long& v) {
    const char* p = s;
    bool neg = false;
    if (*p == '-' || *p == '+') { neg = (*p == '-'); p++; }
    if (!*p) return false;
    int nd = 0;
    long long r = 0;
    while (*p) {
        if (*p < '0' || *p > '9') return false;
        r = r * 10 + (*p - '0');
        if (++nd > 18) return false;
        p++;
    }
    v = neg ? -r : r;
    return true;
}

// parse finite double with strtod, whole token must be consumed.
static inline bool parseD(const char* s, double& v) {
    char* e = nullptr;
    if (!*s) return false;
    // reject hex floats / inf / nan spellings explicitly
    for (const char* q = s; *q; q++) {
        char ch = *q;
        if (!((ch >= '0' && ch <= '9') || ch == '+' || ch == '-' || ch == '.' || ch == 'e' || ch == 'E')) return false;
    }
    v = strtod(s, &e);
    if (e == s || *e) return false;
    return std::isfinite(v);
}

static inline void emit(double pts) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.9f\n", pts);
}
static inline void fail(const char* why) {
    printf("INVALID: %s\n", why);
    printf("POINTS 0\n");
    exit(0);
}
