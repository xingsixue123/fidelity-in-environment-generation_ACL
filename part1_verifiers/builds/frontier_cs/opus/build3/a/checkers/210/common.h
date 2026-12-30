// Shared helpers for all checkers: a bounded, streaming, never-throwing reader
// and the POINTS reporting function.  Copied verbatim into every checker dir.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <cstdint>

// Print the final verdict and exit.  Any NaN / out-of-range value is clamped.
[[noreturn]] static inline void finish(double pts, const char* msg = nullptr) {
    if (!(pts == pts)) pts = 0;  // NaN
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    if (msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    std::exit(0);
}
[[noreturn]] static inline void reject(const char* msg) { finish(0.0, msg); }

// Points from the common "lower band / logarithmic upper band" recipe for a
// minimised objective x with reference a, given the lower-band value Lx.
static inline double logBandMin(double x, double a, double Lx) {
    if (x <= 0) return 100.0;
    if (Lx <= 60.0) return Lx < 0 ? 0 : Lx;
    double p = 60.0 + std::log(a / x);
    if (p > 100) p = 100;
    return p;
}

struct Reader {
    FILE* f = nullptr;
    static const size_t BS = 1 << 16;
    char buf[BS];
    size_t len = 0, pos = 0;
    bool eof = false;
    explicit Reader(const char* path) {
        f = fopen(path, "rb");
        if (!f) eof = true;
    }
    ~Reader() { if (f) fclose(f); }
    inline bool fill() {
        if (eof) return false;
        len = fread(buf, 1, BS, f);
        pos = 0;
        if (len == 0) { eof = true; return false; }
        return true;
    }
    inline int peek() {
        if (pos >= len && !fill()) return -1;
        return (unsigned char)buf[pos];
    }
    inline int get() {
        if (pos >= len && !fill()) return -1;
        return (unsigned char)buf[pos++];
    }
    static inline bool isWS(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    // skip whitespace; return false at EOF
    inline bool skipWS() {
        for (;;) {
            int c = peek();
            if (c < 0) return false;
            if (!isWS(c)) return true;
            pos++;
        }
    }
    // Read a whitespace-delimited token of at most maxLen characters.
    // Returns false at EOF or if the token is longer than maxLen.
    bool token(std::string& s, size_t maxLen = 64) {
        s.clear();
        if (!skipWS()) return false;
        for (;;) {
            int c = peek();
            if (c < 0 || isWS(c)) break;
            if (s.size() >= maxLen) return false;
            s.push_back((char)c);
            pos++;
        }
        return true;
    }
    // Strict integer: optional '-' or '+', then 1..18 digits.
    bool readLL(long long& v) {
        if (!skipWS()) return false;
        int c = peek();
        bool neg = false;
        if (c == '-' || c == '+') { neg = (c == '-'); pos++; c = peek(); }
        if (c < '0' || c > '9') return false;
        long long r = 0;
        int digits = 0;
        while (c >= '0' && c <= '9') {
            if (++digits > 18) return false;
            r = r * 10 + (c - '0');
            pos++;
            c = peek();
        }
        if (c >= 0 && !isWS(c)) return false;  // garbage glued to number
        v = neg ? -r : r;
        return true;
    }
    bool readInt(int& v, long long lo, long long hi) {
        long long x;
        if (!readLL(x)) return false;
        if (x < lo || x > hi) return false;
        v = (int)x;
        return true;
    }
    // Real number (decimal or scientific); rejects nan/inf.
    bool readDouble(double& v) {
        std::string s;
        if (!token(s, 400)) return false;
        for (char ch : s) {
            if (!((ch >= '0' && ch <= '9') || ch == '.' || ch == '-' || ch == '+' || ch == 'e' || ch == 'E')) return false;
        }
        char* end = nullptr;
        v = strtod(s.c_str(), &end);
        if (end == s.c_str() || *end != 0) return false;
        if (!std::isfinite(v)) return false;
        return true;
    }
    // Read one raw line (without the trailing '\n'; a trailing '\r' is removed).
    // Returns false at EOF with nothing read.  If the line is longer than maxLen,
    // 'tooLong' is set and the rest of the line is consumed.
    bool readLine(std::string& s, size_t maxLen, bool& tooLong) {
        s.clear();
        tooLong = false;
        int c = peek();
        if (c < 0) return false;
        for (;;) {
            c = get();
            if (c < 0 || c == '\n') break;
            if (s.size() < maxLen) s.push_back((char)c);
            else tooLong = true;
        }
        if (!s.empty() && s.back() == '\r') s.pop_back();
        return true;
    }
    bool atEOFskipWS() { return !skipWS(); }
};
