// checklib.h -- shared helpers for all checkers (copied into each checkers/<id>/ directory).
// Streaming tokenizer that never loads the whole contestant output into memory,
// strict number parsing, and the POINTS reporting convention.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <cstdint>
#include <string>
#include <vector>
#include <cstdarg>
#include <algorithm>

namespace chk {

// Print a one-line message and the final "POINTS x" line, then exit(0).
[[noreturn]] inline void finish(double pts, const std::string& msg) {
    if (!(pts >= 0.0)) pts = 0.0;          // also maps NaN to 0
    if (pts > 100.0) pts = 100.0;
    std::string m = msg;
    for (char& c : m) if (c == '\n' || c == '\r') c = ' ';
    if (m.size() > 400) m = m.substr(0, 400) + "...";
    std::printf("%s\n", m.c_str());
    std::printf("POINTS %.12f\n", pts);
    std::fflush(stdout);
    std::exit(0);
}
[[noreturn]] inline void invalid(const std::string& msg) { finish(0.0, "INVALID: " + msg); }

// Format helper.
inline std::string fmt(const char* f, ...) __attribute__((format(printf, 1, 2)));
inline std::string fmt(const char* f, ...) {
    char b[1024];
    va_list ap; va_start(ap, f); std::vsnprintf(b, sizeof b, f, ap); va_end(ap);
    return b;
}

class Reader {
    FILE* fp = nullptr;
    std::vector<char> buf;
    size_t pos = 0, len = 0;
    bool done = false;
    std::string name;
    void fill() {
        if (done) return;
        len = std::fread(buf.data(), 1, buf.size(), fp);
        pos = 0;
        if (len == 0) done = true;
    }
public:
    // isOutput: errors on contestant output are reported as INVALID (0 points);
    // errors on input/reference files are internal errors (also 0 points, different message).
    bool isOutput = true;
    Reader() : buf(1 << 16) {}
    bool open(const char* path, bool output) {
        isOutput = output; name = path ? path : "";
        fp = path ? std::fopen(path, "rb") : nullptr;
        if (!fp) { done = true; return false; }
        return true;
    }
    ~Reader() { if (fp) std::fclose(fp); }
    int peek() {
        if (pos >= len) { fill(); if (done) return EOF; }
        return (unsigned char)buf[pos];
    }
    int get() { int c = peek(); if (c != EOF) ++pos; return c; }
    static bool isWs(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v'; }
    // Skip whitespace; return true if at end of file afterwards.
    bool seekEof() { while (true) { int c = peek(); if (c == EOF) return true; if (!isWs(c)) return false; ++pos; } }
    // Read the next whitespace-separated token. Returns false at EOF.
    // If the token is longer than maxLen, `tooLong` is set and the token is truncated
    // (the rest of the token is still consumed, in bounded time per byte).
    bool token(std::string& out, size_t maxLen = 256, bool* tooLong = nullptr) {
        out.clear();
        if (tooLong) *tooLong = false;
        if (seekEof()) return false;
        while (true) {
            int c = peek();
            if (c == EOF || isWs(c)) break;
            ++pos;
            if (out.size() < maxLen) out.push_back((char)c);
            else if (tooLong) *tooLong = true;
        }
        return true;
    }
    [[noreturn]] void fail(const std::string& what) {
        if (isOutput) invalid(what);
        finish(0.0, "INTERNAL ERROR (input/reference file " + name + "): " + what);
    }
    // Strict integer: optional sign followed by 1..19 digits, must fit in int64 and in [lo, hi].
    long long readInt(long long lo, long long hi, const char* what) {
        std::string t; bool tl = false;
        if (!token(t, 40, &tl)) fail(fmt("unexpected end of file while reading %s", what));
        if (tl) fail(fmt("token too long while reading %s", what));
        size_t i = 0; bool neg = false;
        if (i < t.size() && (t[i] == '-' || t[i] == '+')) { neg = (t[i] == '-'); ++i; }
        if (i >= t.size()) fail(fmt("expected integer for %s, got '%s'", what, t.c_str()));
        // skip leading zeros to allow e.g. 007 without overflow concerns
        while (i + 1 < t.size() && t[i] == '0') ++i;
        if (t.size() - i > 19) fail(fmt("integer out of range for %s", what));
        unsigned long long v = 0;
        for (; i < t.size(); ++i) {
            if (t[i] < '0' || t[i] > '9') fail(fmt("expected integer for %s, got '%s'", what, t.c_str()));
            v = v * 10 + (unsigned)(t[i] - '0');
        }
        if (!neg && v > (unsigned long long)INT64_MAX) fail(fmt("integer out of range for %s", what));
        if (neg && v > (unsigned long long)INT64_MAX + 1ULL) fail(fmt("integer out of range for %s", what));
        long long r = neg ? (long long)(0ULL - v) : (long long)v;
        if (r < lo || r > hi) fail(fmt("%s = %lld out of range [%lld, %lld]", what, r, lo, hi));
        return r;
    }
    // Strict finite real: [+-]? (d+ (.d*)? | .d+) ([eE][+-]?d+)?
    double readDouble(const char* what) {
        std::string t; bool tl = false;
        if (!token(t, 200, &tl)) fail(fmt("unexpected end of file while reading %s", what));
        if (tl) fail(fmt("token too long while reading %s", what));
        size_t i = 0, n = t.size();
        if (i < n && (t[i] == '+' || t[i] == '-')) ++i;
        size_t d1 = 0, d2 = 0;
        while (i < n && t[i] >= '0' && t[i] <= '9') { ++i; ++d1; }
        if (i < n && t[i] == '.') { ++i; while (i < n && t[i] >= '0' && t[i] <= '9') { ++i; ++d2; } }
        if (d1 + d2 == 0) fail(fmt("expected real number for %s, got '%s'", what, t.c_str()));
        if (i < n && (t[i] == 'e' || t[i] == 'E')) {
            ++i;
            if (i < n && (t[i] == '+' || t[i] == '-')) ++i;
            size_t d3 = 0;
            while (i < n && t[i] >= '0' && t[i] <= '9') { ++i; ++d3; }
            if (d3 == 0) fail(fmt("expected real number for %s, got '%s'", what, t.c_str()));
        }
        if (i != n) fail(fmt("expected real number for %s, got '%s'", what, t.c_str()));
        errno = 0;
        double v = std::strtod(t.c_str(), nullptr);
        if (!std::isfinite(v)) fail(fmt("non-finite real number for %s", what));
        return v;
    }
    // Expect end of file (only whitespace remaining).
    void expectEof() { if (!seekEof()) fail("extra data after the expected output"); }
};

// Standard two-band score used by all problems:
//   P = Plow if Plow <= 60, else min(100, 60 + ln(r)).
inline double bandScore(double Plow, double r) {
    if (!(Plow > 60.0)) return std::max(0.0, std::isfinite(Plow) ? Plow : 0.0);
    if (!(r > 0.0) || !std::isfinite(r)) return 60.0;   // defensive; callers guarantee r>0
    double P = 60.0 + std::log(r);
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    return P;
}

}  // namespace chk
