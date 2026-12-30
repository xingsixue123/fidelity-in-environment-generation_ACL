// Defensive streaming tokenizer shared by the C++ checkers.
// - Never loads the whole contestant file into memory.
// - Tokens are maximal runs of non-whitespace bytes (whitespace = space \t \n \r \v \f).
// - Over-long tokens are reported as malformed instead of being stored.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <string>

struct TokReader {
    FILE *f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    unsigned char buf[BUFSZ];
    size_t len = 0, pos = 0;
    bool eof = false;
    bool tooLong = false;  // last token exceeded the size cap

    explicit TokReader(const char *path) { f = std::fopen(path, "rb"); if (!f) eof = true; }
    ~TokReader() { if (f) std::fclose(f); }
    bool ok() const { return f != nullptr; }

    int peekc() {
        if (pos < len) return buf[pos];
        if (eof) return -1;
        len = std::fread(buf, 1, BUFSZ, f);
        pos = 0;
        if (len == 0) { eof = true; return -1; }
        return buf[pos];
    }
    int getc_() { int c = peekc(); if (c >= 0) pos++; return c; }
    static bool isws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

    // Reads the next token into tok (at most maxlen bytes kept). Returns false at end of file.
    bool next(std::string &tok, size_t maxlen = 64) {
        tok.clear();
        tooLong = false;
        int c;
        while ((c = peekc()) >= 0 && isws(c)) pos++;
        if (c < 0) return false;
        while ((c = peekc()) >= 0 && !isws(c)) {
            if (tok.size() < maxlen) tok.push_back((char)c); else tooLong = true;
            pos++;
        }
        return true;
    }
    // True if only whitespace remains.
    bool atEOF() {
        int c;
        while ((c = peekc()) >= 0 && isws(c)) pos++;
        return c < 0;
    }
    // Strict integer: optional sign then 1..19 digits, value within [lo, hi].
    bool readInt(long long &v, long long lo, long long hi) {
        std::string t;
        if (!next(t, 40) || tooLong) return false;
        return parseInt(t, v, lo, hi);
    }
    static bool parseInt(const std::string &t, long long &v, long long lo, long long hi) {
        size_t i = 0; bool neg = false;
        if (i < t.size() && (t[i] == '+' || t[i] == '-')) { neg = (t[i] == '-'); i++; }
        if (i >= t.size()) return false;
        // strip leading zeros so long zero-padded numbers still parse
        while (i + 1 < t.size() && t[i] == '0') i++;
        if (t.size() - i > 19) return false;
        unsigned long long acc = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            acc = acc * 10 + (unsigned long long)(t[i] - '0');
        }
        if (!neg && acc > 9223372036854775807ULL) return false;
        if (neg && acc > 9223372036854775808ULL) return false;
        long long val = neg ? (long long)(0ULL - acc) : (long long)acc;
        if (val < lo || val > hi) return false;
        v = val;
        return true;
    }
    // Finite real number in any strtod-accepted decimal/exponent form (no hex, no inf/nan).
    bool readDouble(double &v) {
        std::string t;
        if (!next(t, 400) || tooLong) return false;
        return parseDouble(t, v);
    }
    static bool parseDouble(const std::string &t, double &v) {
        if (t.empty()) return false;
        for (char ch : t) {
            if (!((ch >= '0' && ch <= '9') || ch == '+' || ch == '-' || ch == '.' || ch == 'e' || ch == 'E'))
                return false;
        }
        char *end = nullptr;
        errno = 0;
        double d = std::strtod(t.c_str(), &end);
        if (end == t.c_str() || *end != '\0') return false;
        if (!std::isfinite(d)) return false;
        v = d;
        return true;
    }
};

// Print the verdict line(s) and exit. Points are clamped to [0,100]; NaN -> 0.
[[noreturn]] inline void finish(double points, const char *msg) {
    if (!(points == points)) points = 0;
    if (points < 0) points = 0;
    if (points > 100) points = 100;
    std::printf("%s\n", msg);
    std::printf("POINTS %.12f\n", points);
    std::fflush(stdout);
    std::exit(0);
}
