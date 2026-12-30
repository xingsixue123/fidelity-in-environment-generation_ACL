// Shared helpers for all checkers: streaming tokenizer, strict number parsing,
// verdict printing and the common linear-then-logarithmic scoring rule.
// A copy of this file lives next to every check.cpp (each checker is compiled
// with -I checkers/<id> only).
#pragma once
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <sys/stat.h>

namespace chk {

// ---------------------------------------------------------------- verdicts
[[noreturn]] inline void finish(double pts, const std::string& msg) {
    if (!(pts >= 0.0)) pts = 0.0;  // also catches NaN
    if (pts > 100.0) pts = 100.0;
    std::string clean;
    for (char c : msg) clean += (c >= 32 && c < 127) ? c : '?';
    std::printf("%s\n", clean.c_str());
    std::printf("RATIO %.12f\n", pts / 100.0);
    std::printf("POINTS %.10f\n", pts);
    std::fflush(stdout);
    std::exit(0);
}

[[noreturn]] inline void reject(const std::string& msg) { finish(0.0, "INVALID: " + msg); }

// Shorten arbitrary contestant text before echoing it in a message.
inline std::string shown(const std::string& s) {
    if (s.size() <= 40) return "'" + s + "'";
    return "'" + s.substr(0, 37) + "...'";
}

// ---------------------------------------------------------------- reading
inline bool isWs(int c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
}

// Streaming whitespace tokenizer. Never holds more than one token in memory.
class TokenReader {
    FILE* f_ = nullptr;
    std::vector<char> buf_;
    size_t len_ = 0, pos_ = 0;
    bool eof_ = false;

    bool fill() {
        if (eof_ || !f_) return false;
        len_ = std::fread(buf_.data(), 1, buf_.size(), f_);
        pos_ = 0;
        if (len_ == 0) { eof_ = true; return false; }
        return true;
    }
    int getc_() {
        if (pos_ >= len_ && !fill()) return -1;
        return (unsigned char)buf_[pos_++];
    }
    int peekc_() {
        if (pos_ >= len_ && !fill()) return -1;
        return (unsigned char)buf_[pos_];
    }

public:
    size_t maxTokenLen = 1u << 20;  // longer tokens are rejected outright
    std::string what = "output";     // used in messages

    TokenReader() : buf_(1u << 16) {}
    ~TokenReader() { if (f_) std::fclose(f_); }
    bool open(const char* path) {
        f_ = std::fopen(path, "rb");
        return f_ != nullptr;
    }
    // Opens a contestant output. A missing file reads as empty. Regular files larger than
    // MAX_OUTPUT_BYTES are rejected up front (no valid answer comes close to this size).
    static constexpr long long MAX_OUTPUT_BYTES = 1LL << 30;
    void openOutput(const char* path) {
        struct stat st;
        if (::stat(path, &st) == 0 && S_ISREG(st.st_mode) && (long long)st.st_size > MAX_OUTPUT_BYTES)
            reject("output file larger than 1 GiB");
        open(path);
    }
    // Reads the next token into tok. Returns false at end of file.
    bool next(std::string& tok) {
        tok.clear();
        int c;
        while ((c = peekc_()) != -1 && isWs(c)) pos_++;
        if (c == -1) return false;
        while ((c = peekc_()) != -1 && !isWs(c)) {
            if (tok.size() >= maxTokenLen) reject(what + ": token longer than limit");
            tok.push_back((char)c);
            pos_++;
        }
        return true;
    }
    // True iff only whitespace remains.
    bool atEnd() {
        int c;
        while ((c = peekc_()) != -1 && isWs(c)) pos_++;
        return c == -1;
    }
    void expectEnd() {
        if (!atEnd()) reject(what + ": extra non-whitespace content after the answer");
    }
};

// ---------------------------------------------------------------- numbers
// Plain decimal integer: optional '-', then digits, no leading zeros, no "-0".
// Returns 1 on success, 0 on format error, 2 on overflow (well-formed but outside int64).
inline int parseIntStrict(const std::string& s, long long& out) {
    size_t i = 0;
    bool neg = false;
    if (s.empty()) return 0;
    if (s[0] == '-') { neg = true; i = 1; }
    if (i >= s.size()) return 0;
    for (size_t k = i; k < s.size(); k++)
        if (s[k] < '0' || s[k] > '9') return 0;
    if (s[i] == '0' && (s.size() - i > 1 || neg)) return 0;  // leading zero or -0
    unsigned long long lim = neg ? 9223372036854775808ULL : 9223372036854775807ULL;
    unsigned long long acc = 0;
    for (size_t k = i; k < s.size(); k++) {
        unsigned d = (unsigned)(s[k] - '0');
        if (acc > (lim - d) / 10ULL) return 2;
        acc = acc * 10ULL + d;
    }
    if (neg) out = (acc == 9223372036854775808ULL) ? INT64_MIN : -(long long)acc;
    else out = (long long)acc;
    return 1;
}

// Decimal / exponent real: [+-]? digits* ('.' digits*)? ([eE] [+-]? digits+)?, with at
// least one mantissa digit. Must be finite after conversion.
inline bool parseRealStrict(const std::string& s, double& out) {
    size_t i = 0, n = s.size();
    if (n == 0) return false;
    if (s[i] == '+' || s[i] == '-') i++;
    size_t md = 0;
    while (i < n && s[i] >= '0' && s[i] <= '9') { i++; md++; }
    if (i < n && s[i] == '.') {
        i++;
        while (i < n && s[i] >= '0' && s[i] <= '9') { i++; md++; }
    }
    if (md == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        i++;
        if (i < n && (s[i] == '+' || s[i] == '-')) i++;
        size_t ed = 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') { i++; ed++; }
        if (ed == 0) return false;
    }
    if (i != n) return false;
    errno = 0;
    char* end = nullptr;
    double v = std::strtod(s.c_str(), &end);
    if (end != s.c_str() + n) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

inline long long readInt(TokenReader& r, const std::string& name) {
    std::string t;
    if (!r.next(t)) reject(r.what + ": unexpected end of file while reading " + name);
    long long v;
    int st = parseIntStrict(t, v);
    if (st == 0) reject(r.what + ": malformed integer " + shown(t) + " for " + name);
    if (st == 2) reject(r.what + ": integer out of range " + shown(t) + " for " + name);
    return v;
}

inline double readReal(TokenReader& r, const std::string& name) {
    std::string t;
    if (!r.next(t)) reject(r.what + ": unexpected end of file while reading " + name);
    double v;
    if (!parseRealStrict(t, v)) reject(r.what + ": malformed or non-finite real " + shown(t) + " for " + name);
    return v;
}

// Reads a trusted file (test input / reference) as plain whitespace tokens.
// Failures here are environment problems, not contestant errors.
[[noreturn]] inline void envError(const std::string& msg) { finish(0.0, "CHECKER ERROR: " + msg); }

inline std::vector<std::string> readAllTokens(const char* path, size_t limit = (size_t)-1) {
    std::vector<std::string> v;
    TokenReader r;
    r.what = "reference";
    if (!r.open(path)) return v;
    std::string t;
    while (v.size() < limit && r.next(t)) v.push_back(t);
    return v;
}

// ---------------------------------------------------------------- scoring
// Common rule: P = L if L <= 60, else min(100, 60 + ln(r)).
inline double logBand(double L, double r) {
    if (L <= 60.0) return L < 0.0 ? 0.0 : L;
    if (!(r > 0.0)) return 60.0;
    double p = 60.0 + std::log(r);
    if (p > 100.0) p = 100.0;
    if (p < 60.0) p = 60.0;  // only reachable through rounding at the band edge
    return p;
}

inline std::string fmt(double x, int prec = 12) {
    char b[64];
    std::snprintf(b, sizeof b, "%.*g", prec, x);
    return b;
}

}  // namespace chk
