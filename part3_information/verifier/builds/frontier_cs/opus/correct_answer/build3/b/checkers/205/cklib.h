// cklib.h - small shared library for the scoring checkers.
// Streaming whitespace tokenizer (never loads the whole contestant file),
// strict integer / real parsing, and the "POINTS x" reporting convention.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <climits>
#include <string>
#include <algorithm>

namespace ck {

// ---------------------------------------------------------------- reporting
// Messages may quote contestant bytes: keep stdout printable ASCII, one line, bounded length.
inline std::string sanitize(const std::string& m) {
    std::string r;
    for (unsigned char c : m) {
        if (r.size() >= 400) { r += "..."; break; }
        r.push_back((c >= 0x20 && c < 0x7f) ? (char)c : '?');
    }
    return r;
}
[[noreturn]] inline void finish(double points, const std::string& msg) {
    if (!(points >= 0)) points = 0;          // also catches NaN
    if (points > 100) points = 100;
    std::printf("%s\n", sanitize(msg).c_str());
    std::printf("POINTS %.10f\n", points);
    std::fflush(stdout);
    std::exit(0);
}
[[noreturn]] inline void reject(const std::string& why) { finish(0.0, "INVALID: " + why); }

// Upper (logarithmic) band: min(100, 60 + ln r).
inline double upperBand(double r) {
    double p = 60.0 + std::log(r);
    if (p > 100) p = 100;
    if (p < 60) p = 60;   // only called with r >= 1 in practice
    return p;
}

// ---------------------------------------------------------------- tokenizer
class Reader {
    FILE* f_;
    static const size_t BUFSZ = 1 << 16;
    char buf_[BUFSZ];
    size_t len_ = 0, pos_ = 0;
    bool eof_ = false;
    bool fill() {
        if (eof_) return false;
        len_ = f_ ? std::fread(buf_, 1, BUFSZ, f_) : 0;
        pos_ = 0;
        if (len_ == 0) { eof_ = true; return false; }
        return true;
    }
    static bool isWS(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
public:
    explicit Reader(const char* path) { f_ = std::fopen(path, "rb"); }
    ~Reader() { if (f_) std::fclose(f_); }
    bool ok() const { return f_ != nullptr; }
    int peek() { if (pos_ >= len_ && !fill()) return EOF; return (unsigned char)buf_[pos_]; }
    int get() { int c = peek(); if (c != EOF) ++pos_; return c; }
    // Skip whitespace; return false at EOF.
    bool skipWS() { for (;;) { int c = peek(); if (c == EOF) return false; if (!isWS(c)) return true; ++pos_; } }
    // True if only whitespace remains.
    bool atEOF() { return !skipWS(); }
    // Read next token. Returns 0 on EOF, 1 on success, 2 if the token is longer than maxLen
    // (the token is still fully consumed).
    int token(std::string& s, size_t maxLen = 256) {
        s.clear();
        if (!skipWS()) return 0;
        bool tooLong = false;
        for (;;) {
            int c = peek();
            if (c == EOF || isWS(c)) break;
            ++pos_;
            if (s.size() < maxLen) s.push_back((char)c); else tooLong = true;
        }
        return tooLong ? 2 : 1;
    }
};

// Strict integer: [+-]?[0-9]+ ; value must fit in [lo, hi].
inline bool parseInt(const std::string& s, long long lo, long long hi, long long& out) {
    if (s.empty()) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '+' || s[0] == '-') { neg = (s[0] == '-'); i = 1; }
    if (i >= s.size()) return false;
    // magnitude up to ~9.2e18; reject absurdly long numbers early (leading zeros allowed but bounded)
    unsigned long long v = 0;
    for (; i < s.size(); ++i) {
        char c = s[i];
        if (c < '0' || c > '9') return false;
        if (v > 900000000000000000ULL) return false;   // would exceed ~9e18 range
        v = v * 10 + (unsigned long long)(c - '0');
    }
    if (v > 4000000000000000000ULL) return false;
    long long sv = neg ? -(long long)v : (long long)v;
    if (sv < lo || sv > hi) return false;
    out = sv;
    return true;
}

// Real number in any format accepted by strtod (decimal, exponent, hex-float);
// must be finite and consume the whole token.
inline bool parseReal(const std::string& s, double& out) {
    if (s.empty()) return false;
    const char* b = s.c_str();
    char* e = nullptr;
    errno = 0;
    double v = std::strtod(b, &e);
    if (e == b || *e != '\0') return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// Convenience wrappers on a Reader that reject on failure.
inline long long needInt(Reader& r, long long lo, long long hi, const char* what) {
    std::string t; int st = r.token(t, 64);
    if (st == 0) reject(std::string("unexpected end of output while reading ") + what);
    long long v;
    if (st == 2 || !parseInt(t, lo, hi, v))
        reject(std::string("bad integer for ") + what + ": '" + t.substr(0, 40) + "'");
    return v;
}
inline double needReal(Reader& r, const char* what) {
    std::string t; int st = r.token(t, 512);
    if (st == 0) reject(std::string("unexpected end of output while reading ") + what);
    double v;
    if (st == 2 || !parseReal(t, v)) reject(std::string("bad real for ") + what + ": '" + t.substr(0, 40) + "'");
    return v;
}
inline void needEOF(Reader& r) {
    if (!r.atEOF()) {
        std::string t; r.token(t, 40);
        reject("extra data after the expected output: '" + t + "'");
    }
}

// Reading trusted files (input / reference): abort with a clear judge error if malformed.
[[noreturn]] inline void judgeError(const std::string& why) {
    std::printf("JUDGE ERROR: %s\n", sanitize(why).c_str());
    std::printf("POINTS 0\n");
    std::exit(0);
}
inline long long inInt(Reader& r, const char* what) {
    std::string t; if (r.token(t, 64) != 1) judgeError(std::string("cannot read ") + what);
    long long v; if (!parseInt(t, LLONG_MIN / 2, LLONG_MAX / 2, v)) judgeError(std::string("bad ") + what);
    return v;
}
inline double inReal(Reader& r, const char* what) {
    std::string t; if (r.token(t, 512) != 1) judgeError(std::string("cannot read ") + what);
    double v; if (!parseReal(t, v)) judgeError(std::string("bad ") + what);
    return v;
}

// Reference files are "key value" lines; fetch the value for a key (as string). Returns false if absent.
inline bool refLookup(const char* path, const std::string& key, std::string& val) {
    Reader r(path);
    if (!r.ok()) return false;
    std::string k, v;
    while (r.token(k, 256) == 1) {
        if (r.token(v, 512) != 1) return false;
        if (k == key) { val = v; return true; }
    }
    return false;
}

}  // namespace ck
