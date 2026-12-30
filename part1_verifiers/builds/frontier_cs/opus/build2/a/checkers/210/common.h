// Shared helpers for the checkers (a copy lives next to every check.cpp).
// Streaming, allocation-bounded reading of possibly adversarial contestant output,
// strict integer / real parsing, and a single exit path that prints "POINTS x".
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <cstdint>

namespace chk {

[[noreturn]] inline void finish(double pts, const std::string& msg) {
    if (!(pts >= 0)) pts = 0;          // also catches NaN
    if (pts > 100) pts = 100;
    std::fflush(stdout);
    std::printf("%s\n", msg.c_str());
    std::printf("POINTS %.6f\n", pts);
    std::fflush(stdout);
    std::exit(0);
}
[[noreturn]] inline void fail(const std::string& msg) { finish(0.0, "INVALID: " + msg); }

class Reader {
    FILE* f_ = nullptr;
    std::vector<char> buf_;
    size_t len_ = 0, pos_ = 0;
    bool eof_ = false;
    void refill() {
        if (eof_) return;
        len_ = std::fread(buf_.data(), 1, buf_.size(), f_);
        pos_ = 0;
        if (len_ == 0) eof_ = true;
    }
public:
    explicit Reader(const char* path) : buf_(1 << 16) {
        f_ = std::fopen(path, "rb");
        if (!f_) eof_ = true;
    }
    ~Reader() { if (f_) std::fclose(f_); }
    bool opened() const { return f_ != nullptr; }
    // -1 at EOF
    inline int peek() {
        if (pos_ >= len_) { refill(); if (pos_ >= len_) return -1; }
        return (unsigned char)buf_[pos_];
    }
    inline int get() {
        int c = peek();
        if (c >= 0) ++pos_;
        return c;
    }
    static inline bool isWs(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v'; }
    void skipWs() { int c; while ((c = peek()) >= 0 && isWs(c)) ++pos_; }
    // Reads the next whitespace-delimited token. Returns false at EOF (no token).
    // If the token is longer than maxLen, *tooLong is set and the token is truncated
    // (the rest is still consumed so parsing can continue).
    bool token(std::string& s, size_t maxLen = 64, bool* tooLong = nullptr) {
        skipWs();
        s.clear();
        if (tooLong) *tooLong = false;
        int c = peek();
        if (c < 0) return false;
        while ((c = peek()) >= 0 && !isWs(c)) {
            ++pos_;
            if (s.size() < maxLen) s.push_back((char)c);
            else if (tooLong) *tooLong = true;
        }
        return true;
    }
    // Strict integer: optional sign then digits only, must fit in long long.
    static bool parseLL(const std::string& s, long long& v) {
        if (s.empty() || s.size() > 20) return false;
        size_t i = 0; bool neg = false;
        if (s[0] == '-' || s[0] == '+') { neg = (s[0] == '-'); i = 1; }
        if (i >= s.size()) return false;
        unsigned long long acc = 0;
        for (; i < s.size(); ++i) {
            if (s[i] < '0' || s[i] > '9') return false;
            if (acc > 922337203685477580ULL) return false;
            acc = acc * 10 + (unsigned)(s[i] - '0');
            if (acc > 9223372036854775807ULL) return false;
        }
        v = neg ? -(long long)acc : (long long)acc;
        return true;
    }
    // Integer token (optional sign, then decimal digits; must fit in a signed 64-bit value).
    // Parsed in place (no allocation). Returns false at EOF or on a malformed token;
    // the whole token is consumed either way.
    bool readLL(long long& v) {
        skipWs();
        int c = peek();
        if (c < 0) return false;
        bool neg = false, ok = true;
        int digits = 0;
        unsigned long long acc = 0;
        if (c == '-' || c == '+') { neg = (c == '-'); ++pos_; }
        while ((c = peek()) >= 0 && !isWs(c)) {
            ++pos_;
            if (c < '0' || c > '9') { ok = false; continue; }
            if (!ok) continue;
            if (acc > 922337203685477580ULL) { ok = false; continue; }
            acc = acc * 10 + (unsigned)(c - '0');
            if (acc > 9223372036854775807ULL) { ok = false; continue; }
            ++digits;
        }
        if (!ok || digits == 0) return false;
        v = neg ? -(long long)acc : (long long)acc;
        return true;
    }
    bool readInt(long long& v, long long lo, long long hi) {
        if (!readLL(v)) return false;
        return v >= lo && v <= hi;
    }
    // Finite real number token (decimal / scientific notation).
    bool readDouble(double& v) {
        std::string s; bool tl = false;
        if (!token(s, 400, &tl) || tl) return false;
        // allowed characters only
        for (char ch : s) {
            if (!((ch >= '0' && ch <= '9') || ch == '+' || ch == '-' || ch == '.' || ch == 'e' || ch == 'E')) return false;
        }
        char* end = nullptr;
        v = std::strtod(s.c_str(), &end);
        if (end != s.c_str() + s.size()) return false;
        return std::isfinite(v);
    }
    // Reads one line (without the terminating '\n'; a trailing '\r' is removed).
    // Returns false at EOF when nothing is left. Lines longer than maxLen are truncated
    // (rest consumed) and *tooLong is set.
    bool line(std::string& s, size_t maxLen = 1 << 20, bool* tooLong = nullptr) {
        s.clear();
        if (tooLong) *tooLong = false;
        int c = peek();
        if (c < 0) return false;
        while ((c = get()) >= 0 && c != '\n') {
            if (s.size() < maxLen) s.push_back((char)c);
            else if (tooLong) *tooLong = true;
        }
        if (!s.empty() && s.back() == '\r') s.pop_back();
        return true;
    }
    bool atEofIgnoringWs() { skipWs(); return peek() < 0; }
};

// Reads a whole (small, trusted) file such as the test input or the reference file.
inline std::string slurp(const char* path) {
    std::string out;
    FILE* f = std::fopen(path, "rb");
    if (!f) return out;
    char b[1 << 16];
    size_t n;
    while ((n = std::fread(b, 1, sizeof b, f)) > 0) out.append(b, n);
    std::fclose(f);
    return out;
}

// The drifted "lower band / logarithmic upper band" rule shared by most problems.
// lowerPts: the lower-band value L (already clamped at >= 0 by caller if needed).
// ratio r: improvement factor relative to the 60-point reference.
inline double bandScore(double lowerPts, double r) {
    if (lowerPts <= 60.0) return lowerPts < 0 ? 0.0 : lowerPts;
    if (!(r > 0)) return 0.0;
    double p = 60.0 + std::log(r);
    if (p > 100.0) p = 100.0;
    if (p < 60.0) p = 60.0;  // cannot happen when L>60 and the formulas agree; guard rounding
    return p;
}

}  // namespace chk
