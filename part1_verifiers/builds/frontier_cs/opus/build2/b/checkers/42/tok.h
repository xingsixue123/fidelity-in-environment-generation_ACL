// Shared robust streaming tokenizer + scoring helpers for the checkers.
// Never reads more than needed; tokens longer than MAXTOK are rejected.
// Copy this header next to each check.cpp (compiled with -I checkers/<id>).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <string>

namespace chk {

static const size_t MAXTOK = 64;

struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    char buf[BUFSZ];
    size_t len = 0, pos = 0;
    bool eof = false;

    bool open(const char* path) {
        f = fopen(path, "rb");
        if (!f) { eof = true; return false; }
        return true;
    }
    ~Reader() { if (f) fclose(f); }
    inline int peekc() {
        if (pos < len) return (unsigned char)buf[pos];
        if (eof || !f) return EOF;
        len = fread(buf, 1, BUFSZ, f);
        pos = 0;
        if (len == 0) { eof = true; return EOF; }
        return (unsigned char)buf[pos];
    }
    inline int getc_() { int c = peekc(); if (c != EOF) pos++; return c; }
    static inline bool isws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v'; }
    void skipws() { int c; while ((c = peekc()) != EOF && isws(c)) pos++; }
    // Read next whitespace-delimited token. Returns false on EOF (no token) or
    // if the token is longer than maxlen (sets toolong=true).
    bool toolong = false;
    bool next(std::string& tok, size_t maxlen = MAXTOK) {
        tok.clear(); toolong = false;
        skipws();
        int c = peekc();
        if (c == EOF) return false;
        while ((c = peekc()) != EOF && !isws(c)) {
            if (tok.size() >= maxlen) { toolong = true; return false; }  // abort early
            tok.push_back((char)c);
            pos++;
        }
        return true;
    }
    // True iff there is another non-whitespace token.
    bool hasMore() { skipws(); return peekc() != EOF; }

    // Strict integer: optional sign, 1..19 digits, value within [lo, hi].
    bool readInt(long long& v, long long lo, long long hi) {
        std::string t;
        if (!next(t)) return false;
        return parseInt(t, v) && v >= lo && v <= hi;
    }
    static bool parseInt(const std::string& t, long long& v) {
        size_t i = 0; bool neg = false;
        if (i < t.size() && (t[i] == '-' || t[i] == '+')) { neg = (t[i] == '-'); i++; }
        if (i >= t.size()) return false;
        if (t.size() - i > 19) return false;
        unsigned long long x = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            x = x * 10 + (unsigned)(t[i] - '0');
        }
        if (!neg && x > 9223372036854775807ULL) return false;
        if (neg && x > 9223372036854775808ULL) return false;
        v = neg ? (long long)(0 - x) : (long long)x;
        return true;
    }
    // Strict finite real: whole token must be consumed by strtod.
    bool readDouble(double& v) {
        std::string t;
        if (!next(t)) return false;
        return parseDouble(t, v);
    }
    static bool parseDouble(const std::string& t, double& v) {
        if (t.empty()) return false;
        // reject hex floats / inf / nan spelled out: only allow [0-9+-.eE]
        for (char c : t) {
            if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
        }
        char* end = nullptr;
        errno = 0;
        v = strtod(t.c_str(), &end);
        if (end != t.c_str() + t.size()) return false;
        if (!std::isfinite(v)) return false;
        return true;
    }
};

// Final verdict printing. Always prints POINTS line as the last line.
[[noreturn]] inline void finish(double points, const char* msg = "") {
    if (!(points >= 0)) points = 0;   // also catches NaN
    if (points > 100) points = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.10f\n", points);
    fflush(stdout);
    exit(0);
}
[[noreturn]] inline void invalid(const char* msg) {
    printf("INVALID: %s\n", msg);
    finish(0.0);
}

// Upper-band helper shared by all problems: lower band P_low already computed.
// If P_low <= 60 -> max(0, P_low); else min(100, 60 + ln(r)) (r > 0 required).
inline double bandScore(double P_low, double r) {
    if (!(P_low > 60.0)) return P_low < 0 ? 0.0 : P_low;
    if (!(r > 0)) return 0.0;
    double P = 60.0 + std::log(r);
    if (P > 100.0) P = 100.0;
    if (P < 0) P = 0;
    return P;
}

} // namespace chk
