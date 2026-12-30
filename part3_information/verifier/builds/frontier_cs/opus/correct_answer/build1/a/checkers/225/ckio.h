// Shared helpers for the checkers: robust streaming token reader and verdict output.
// Every checker prints "POINTS <x>" as its last line and exits with status 0.
#pragma once
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>

[[noreturn]] inline void finish(double pts) {
    if (!(pts >= 0.0)) pts = 0.0;  // also maps NaN to 0
    if (pts > 100.0) pts = 100.0;
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}

// Print a diagnostic message and award 0 points.
[[noreturn]] inline void fail(const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    printf("INVALID: ");
    vprintf(fmt, ap);
    printf("\n");
    va_end(ap);
    finish(0.0);
}

inline void note(const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vprintf(fmt, ap);
    printf("\n");
    va_end(ap);
}

inline bool is_ws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

// Strict integer parse: optional sign, 1..18 digits, nothing else.
inline bool parse_ll(const std::string& s, long long& v) {
    size_t i = 0, n = s.size();
    bool neg = false;
    if (i < n && (s[i] == '+' || s[i] == '-')) { neg = (s[i] == '-'); i++; }
    if (i >= n || n - i > 18) return false;
    long long x = 0;
    for (; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        x = x * 10 + (s[i] - '0');
    }
    v = neg ? -x : x;
    return true;
}

// Strict finite real parse (decimal or scientific notation; rejects nan/inf/hex).
inline bool parse_real(const std::string& s, long double& v) {
    if (s.empty() || s.size() > 200) return false;
    for (char c : s) {
        if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
    }
    char* end = nullptr;
    errno = 0;
    long double x = strtold(s.c_str(), &end);
    if (end != s.c_str() + s.size()) return false;
    if (!std::isfinite((double)x) || !std::isfinite(x)) return false;
    v = x;
    return true;
}

// Buffered streaming reader (works on arbitrarily large files without loading them whole).
struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 20;
    char* buf = nullptr;
    size_t len = 0, pos = 0;
    bool eof = false;

    explicit Reader(const char* path) {
        f = fopen(path, "rb");
        buf = (char*)malloc(BUFSZ);
        if (!f) eof = true;
    }
    ~Reader() {
        if (f) fclose(f);
        free(buf);
    }
    bool ok() const { return f != nullptr; }
    bool fill() {
        if (eof) return false;
        len = fread(buf, 1, BUFSZ, f);
        pos = 0;
        if (len == 0) { eof = true; return false; }
        return true;
    }
    inline int peek() {
        if (pos >= len && !fill()) return EOF;
        return (unsigned char)buf[pos];
    }
    inline int get() {
        if (pos >= len && !fill()) return EOF;
        return (unsigned char)buf[pos++];
    }
    void skip_ws() {
        for (;;) {
            int c = peek();
            if (c == EOF || !is_ws(c)) return;
            pos++;
        }
    }
    // 0 = token read, 1 = EOF (no token), 2 = token longer than maxlen (consumed, invalid)
    int token(std::string& s, size_t maxlen = 64) {
        s.clear();
        skip_ws();
        int c = peek();
        if (c == EOF) return 1;
        bool toolong = false;
        for (;;) {
            c = peek();
            if (c == EOF || is_ws(c)) break;
            pos++;
            if (s.size() < maxlen) s.push_back((char)c);
            else toolong = true;
        }
        return toolong ? 2 : 0;
    }
    // Read one line (without the '\n'); returns false at EOF with nothing read.
    // Lines longer than maxlen are truncated and *trunc is set.
    bool line(std::string& s, size_t maxlen, bool* trunc) {
        s.clear();
        if (trunc) *trunc = false;
        if (peek() == EOF) return false;
        for (;;) {
            if (pos >= len && !fill()) break;
            const char* st = buf + pos;
            const char* nl = (const char*)memchr(st, '\n', len - pos);
            size_t chunk = nl ? (size_t)(nl - st) : (len - pos);
            size_t room = s.size() < maxlen ? maxlen - s.size() : 0;
            if (chunk > room) {
                if (trunc) *trunc = true;
                s.append(st, room);
            } else {
                s.append(st, chunk);
            }
            pos += chunk;
            if (nl) { pos++; break; }
        }
        return true;
    }
    bool at_eof() {
        skip_ws();
        return peek() == EOF;
    }
    // Convenience: read an integer token in [lo, hi]; returns false if missing/malformed/out of range.
    bool read_int(long long& v, long long lo, long long hi) {
        std::string t;
        if (token(t, 40) != 0) return false;
        if (!parse_ll(t, v)) return false;
        return v >= lo && v <= hi;
    }
    bool read_real(long double& v) {
        std::string t;
        if (token(t, 200) != 0) return false;
        return parse_real(t, v);
    }
};

// Piecewise "logarithmic upper band" used by every problem in this set.
// lowband: the lower-band points value (already computed by the caller);
// r: improvement factor (reference/objective for minimisation, objective/reference for maximisation).
inline double log_band(double lowband, double r) {
    if (lowband <= 60.0) return lowband < 0 ? 0.0 : lowband;
    if (!(r > 0)) return 0.0;
    double p = 60.0 + std::log(r);
    if (p > 100.0) p = 100.0;
    if (p < 0.0) p = 0.0;
    return p;
}
