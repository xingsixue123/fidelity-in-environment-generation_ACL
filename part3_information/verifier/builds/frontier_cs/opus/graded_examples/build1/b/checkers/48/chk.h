// Shared helpers for the checkers: robust streaming tokenizer, strict number
// parsing and the final "POINTS x" report.  Every checker includes this file
// (a copy lives next to each check.cpp so that `-I checkers/<id>` finds it).
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

namespace chk {

// Prints the verdict and terminates.  P is clamped to [0,100]; NaN -> 0.
[[noreturn]] inline void finish(double P, const char* msg = "") {
    if (!(P == P)) P = 0;  // NaN
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (msg && *msg) std::printf("%s\n", msg);
    std::printf("POINTS %.6f\n", P);
    std::fflush(stdout);
    std::exit(0);
}

[[noreturn]] inline void reject(const char* msg) { finish(0.0, msg); }

// Streaming whitespace-separated tokenizer with bounded token length, so that
// huge or binary contestant output can never exhaust memory.
class Reader {
   public:
    explicit Reader(const char* path) {
        f_ = path ? std::fopen(path, "rb") : nullptr;
        buf_ = static_cast<char*>(std::malloc(kBuf));
    }
    ~Reader() {
        if (f_) std::fclose(f_);
        std::free(buf_);
    }
    bool ok() const { return f_ != nullptr && buf_ != nullptr; }

    // Reads the next token into tok (at most `cap` chars, default kMaxTok).
    // Returns false at end of file.  Over-long tokens are flagged via
    // tooLong() and truncated (callers treat them as malformed).
    bool next(std::string& tok, size_t cap = kMaxTok) {
        tok.clear();
        too_long_ = false;
        int c;
        do {
            c = get();
            if (c < 0) return false;
        } while (isSpace(c));
        while (c >= 0 && !isSpace(c)) {
            if (tok.size() < cap)
                tok.push_back(static_cast<char>(c));
            else
                too_long_ = true;
            c = get();
        }
        return true;
    }
    bool tooLong() const { return too_long_; }

    // True if only whitespace remains.
    bool atEof() {
        int c;
        do {
            c = get();
            if (c < 0) return true;
        } while (isSpace(c));
        unget_ = c;
        return false;
    }

    // Reads a whole line (without the trailing '\n' / '\r'), bounded length.
    // Returns false at EOF with nothing read.
    bool line(std::string& s, size_t maxLen) {
        s.clear();
        int c = get();
        if (c < 0) return false;
        while (c >= 0 && c != '\n') {
            if (s.size() < maxLen) s.push_back(static_cast<char>(c));
            c = get();
        }
        while (!s.empty() && (s.back() == '\r')) s.pop_back();
        return true;
    }

   private:
    static constexpr size_t kBuf = 1 << 16;
    static constexpr size_t kMaxTok = 512;
    static bool isSpace(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
    int get() {
        if (unget_ >= 0) {
            int c = unget_;
            unget_ = -1;
            return c;
        }
        if (pos_ == len_) {
            if (!f_ || !buf_) return -1;
            len_ = std::fread(buf_, 1, kBuf, f_);
            pos_ = 0;
            if (len_ == 0) return -1;
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }
    FILE* f_ = nullptr;
    char* buf_ = nullptr;
    size_t len_ = 0, pos_ = 0;
    int unget_ = -1;
    bool too_long_ = false;
};

// Strict signed decimal integer: optional '-' or '+', then 1..19 digits,
// no other characters, range-checked against [lo, hi].
inline bool parseInt(const std::string& s, long long lo, long long hi, long long& out) {
    size_t i = 0, n = s.size();
    bool neg = false;
    if (i < n && (s[i] == '-' || s[i] == '+')) {
        neg = (s[i] == '-');
        ++i;
    }
    if (i == n) return false;
    unsigned long long v = 0;
    const unsigned long long lim = 9223372036854775807ULL;
    for (; i < n; ++i) {
        char c = s[i];
        if (c < '0' || c > '9') return false;
        unsigned d = static_cast<unsigned>(c - '0');
        if (v > (lim - d) / 10) return false;  // overflow
        v = v * 10 + d;
    }
    long long x = neg ? -static_cast<long long>(v) : static_cast<long long>(v);
    if (x < lo || x > hi) return false;
    out = x;
    return true;
}

// Strict finite decimal real: [+-]? (digits [. digits?] | . digits) ([eE][+-]?digits)?
// Rejects nan/inf/hex floats and anything else strtod would otherwise accept.
inline bool parseReal(const std::string& s, double& out) {
    size_t i = 0, n = s.size();
    if (n == 0) return false;
    if (s[i] == '+' || s[i] == '-') ++i;
    size_t d1 = 0, d2 = 0;
    while (i < n && s[i] >= '0' && s[i] <= '9') ++i, ++d1;
    if (i < n && s[i] == '.') {
        ++i;
        while (i < n && s[i] >= '0' && s[i] <= '9') ++i, ++d2;
    }
    if (d1 + d2 == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        size_t d3 = 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') ++i, ++d3;
        if (d3 == 0) return false;
    }
    if (i != n) return false;
    char* end = nullptr;
    double v = std::strtod(s.c_str(), &end);
    if (end != s.c_str() + n) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// Convenience wrappers that reject the submission on failure.
inline long long needInt(Reader& r, long long lo, long long hi, const char* what) {
    std::string t;
    long long v;
    if (!r.next(t)) {
        char m[256];
        std::snprintf(m, sizeof m, "unexpected end of output while reading %s", what);
        reject(m);
    }
    if (r.tooLong() || !parseInt(t, lo, hi, v)) {
        char m[256];
        std::snprintf(m, sizeof m, "bad %s: '%.40s' (expected integer in [%lld, %lld])", what,
                      t.c_str(), lo, hi);
        reject(m);
    }
    return v;
}

inline double needReal(Reader& r, const char* what) {
    std::string t;
    double v;
    if (!r.next(t)) {
        char m[256];
        std::snprintf(m, sizeof m, "unexpected end of output while reading %s", what);
        reject(m);
    }
    if (r.tooLong() || !parseReal(t, v)) {
        char m[256];
        std::snprintf(m, sizeof m, "bad %s: '%.40s' (expected finite real)", what, t.c_str());
        reject(m);
    }
    return v;
}

inline void needEof(Reader& r) {
    if (!r.atEof()) reject("extra content after the expected output");
}

// Standard two-band score used by all problems in this set.
// lowBand: the historical low-score expression (already in points).
// ratio  : improvement factor r relative to the physical reference (>0).
inline double bandScore(double lowBand, double ratio) {
    if (!(lowBand == lowBand)) return 0;
    if (lowBand <= 60) return lowBand < 0 ? 0 : lowBand;
    if (!(ratio > 0)) return 60;  // cannot happen for valid inputs
    double P = 60 + std::log(ratio);
    if (P > 100) P = 100;
    if (P < 60) P = 60;  // continuity guard (lowBand > 60 implies r >= 1 here)
    return P;
}

}  // namespace chk
