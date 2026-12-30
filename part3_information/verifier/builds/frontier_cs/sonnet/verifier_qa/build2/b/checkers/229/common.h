// Shared helpers for all checkers (a copy of this file sits next to every check.cpp).
//
// Conventions (see DECISIONS.md):
//  * Every file is read as a stream of whitespace separated tokens (space, \t, \n, \r, \v, \f).
//  * Integer tokens: [-]digits, no '+', no leading zeros, no "-0".  Overflow of long long = format error.
//  * Real tokens: [+-]? (digits ['.' digits*] | '.' digits) ([eE][+-]?digits)?  and finite.
//  * After the last token the answer requires, only whitespace may follow.
//  * Whatever happens, the last stdout line is "POINTS <x>", x in [0,100], and the exit status is 0.
#pragma once
#include <bits/stdc++.h>

namespace cc {

[[noreturn]] inline void done(double pts, const char* msg = nullptr) {
    if (msg) printf("%s\n", msg);
    if (!(pts >= 0.0)) pts = 0.0;          // also catches NaN
    if (pts > 100.0) pts = 100.0;
    printf("POINTS %.10f\n", pts);
    fflush(stdout);
    std::_Exit(0);
}
[[noreturn]] inline void invalid(const char* why) {
    printf("INVALID: %s\n", why);
    done(0.0);
}

inline bool is_ws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    unsigned char buf[BUFSZ];
    size_t pos = 0, len = 0;
    bool eof = false;
    bool open(const char* path) {
        f = fopen(path, "rb");
        return f != nullptr;
    }
    ~Reader() { if (f) fclose(f); }
    int peek() {
        if (pos == len) {
            if (eof || !f) return -1;
            len = fread(buf, 1, BUFSZ, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return buf[pos];
    }
    int get() { int c = peek(); if (c >= 0) pos++; return c; }
    // 1 = token stored in out; 0 = clean EOF (only whitespace left); -1 = token longer than cap-1
    int next(char* out, size_t cap) {
        int c;
        while ((c = peek()) >= 0 && is_ws(c)) pos++;
        if (c < 0) return 0;
        size_t n = 0;
        bool too_long = false;
        while ((c = peek()) >= 0 && !is_ws(c)) {
            if (n + 1 < cap) out[n++] = (char)c; else too_long = true;
            pos++;
        }
        out[n] = 0;
        return too_long ? -1 : 1;
    }
    // unbounded token (only used for trusted input files); false on EOF
    bool next_string(std::string& out) {
        int c;
        while ((c = peek()) >= 0 && is_ws(c)) pos++;
        if (c < 0) return false;
        out.clear();
        while ((c = peek()) >= 0 && !is_ws(c)) { out.push_back((char)c); pos++; }
        return true;
    }
    // true iff nothing but whitespace remains
    bool rest_blank() {
        int c;
        while ((c = peek()) >= 0) {
            if (!is_ws(c)) return false;
            pos++;
        }
        return true;
    }
};

inline bool parse_int(const char* s, long long& v) {
    const char* p = s;
    bool neg = false;
    if (*p == '-') { neg = true; p++; }
    if (!*p) return false;
    if (*p == '0' && p[1] != 0) return false;           // leading zero
    if (*p == '0' && neg) return false;                 // -0
    unsigned long long x = 0;
    for (; *p; p++) {
        if (*p < '0' || *p > '9') return false;
        unsigned d = *p - '0';
        if (x > (ULLONG_MAX - d) / 10) return false;
        x = x * 10 + d;
    }
    if (neg) {
        if (x > (unsigned long long)LLONG_MAX + 1ULL) return false;
        v = (x == (unsigned long long)LLONG_MAX + 1ULL) ? LLONG_MIN : -(long long)x;
    } else {
        if (x > (unsigned long long)LLONG_MAX) return false;
        v = (long long)x;
    }
    return true;
}

inline bool parse_real(const char* s, double& v) {
    const char* p = s;
    if (*p == '+' || *p == '-') p++;
    int nd = 0;
    while (*p >= '0' && *p <= '9') { p++; nd++; }
    if (*p == '.') {
        p++;
        while (*p >= '0' && *p <= '9') { p++; nd++; }
    }
    if (nd == 0) return false;
    if (*p == 'e' || *p == 'E') {
        p++;
        if (*p == '+' || *p == '-') p++;
        int ne = 0;
        while (*p >= '0' && *p <= '9') { p++; ne++; }
        if (ne == 0) return false;
    }
    if (*p != 0) return false;
    char* end = nullptr;
    double d = strtod(s, &end);          // grammar already validated; "C" locale (no setlocale call)
    if (!end || *end != 0) return false;
    if (!std::isfinite(d)) return false;
    v = d;
    return true;
}

// ---- token level helpers on a Reader (answers of contestants) ----
static const size_t TOKCAP = 4096;

// Read next integer token; returns false if missing / malformed.
inline bool rd_int(Reader& R, long long& v) {
    char tok[TOKCAP];
    if (R.next(tok, TOKCAP) != 1) return false;
    return parse_int(tok, v);
}
inline bool rd_real(Reader& R, double& v) {
    char tok[TOKCAP];
    if (R.next(tok, TOKCAP) != 1) return false;
    return parse_real(tok, v);
}

// ---- trusted input / reference reading (never fatal for the contestant) ----
struct Input {
    Reader R;
    explicit Input(const char* path) {
        if (!R.open(path)) { printf("INTERNAL: cannot open input file\n"); done(0.0); }
    }
    long long ll() {
        long long v;
        if (!rd_int(R, v)) { printf("INTERNAL: malformed input file\n"); done(0.0); }
        return v;
    }
    std::string word() {
        std::string w;
        if (!R.next_string(w)) { printf("INTERNAL: malformed input file\n"); done(0.0); }
        return w;
    }
};

inline double ln_(double x) { return std::log(x); }

}  // namespace cc

// Each check.cpp defines  void run(const char* inPath, const char* outPath, const char* refPath);
void run(const char* inPath, const char* outPath, const char* refPath);

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage: check <in> <out> [ref]\n"); cc::done(0.0); }
    const char* ref = argc >= 4 ? argv[3] : "";
    try {
        run(argv[1], argv[2], ref);
    } catch (const std::exception& e) {
        printf("INVALID: internal exception (%s)\n", e.what());
        cc::done(0.0);
    } catch (...) {
        printf("INVALID: internal exception\n");
        cc::done(0.0);
    }
    cc::done(0.0, "INTERNAL: run() returned without a verdict");
}
