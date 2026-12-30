// Shared helpers for the checkers: a streaming, bounded tokenizer that never
// reads more than needed, strict number parsing, and the POINTS reporting.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>

namespace ck {

[[noreturn]] inline void finish(double pts, const char* msg = nullptr) {
    if (!(pts == pts)) pts = 0;  // NaN guard
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    if (msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    std::_Exit(0);
}

[[noreturn]] inline void reject(const std::string& why) {
    printf("INVALID: %s\n", why.c_str());
    finish(0);
}

// Streaming reader over a file with a large buffer.
struct Reader {
    FILE* f = nullptr;
    std::vector<char> buf;
    size_t len = 0, pos = 0;
    bool eof = false;
    explicit Reader(const char* path, size_t bufsz = 1 << 20) : buf(bufsz) {
        f = fopen(path, "rb");
        if (!f) eof = true;
    }
    ~Reader() { if (f) fclose(f); }
    bool fill() {
        if (eof) return false;
        len = fread(buf.data(), 1, buf.size(), f);
        pos = 0;
        if (len == 0) { eof = true; return false; }
        return true;
    }
    // returns -1 at end of file
    inline int peek() {
        if (pos >= len && !fill()) return -1;
        return (unsigned char)buf[pos];
    }
    inline int get() {
        if (pos >= len && !fill()) return -1;
        return (unsigned char)buf[pos++];
    }
    static inline bool isws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    // Skip whitespace; read a token of at most maxlen chars.
    // Returns false if EOF reached before any token. If the token is longer than
    // maxlen, `too_long` is set and the rest of the token is skipped.
    bool token(std::string& s, size_t maxlen = 64, bool* too_long = nullptr) {
        s.clear();
        int c;
        while ((c = peek()) != -1 && isws(c)) pos++;
        if (c == -1) return false;
        bool tl = false;
        while ((c = peek()) != -1 && !isws(c)) {
            if (s.size() < maxlen) s.push_back((char)c); else tl = true;
            pos++;
        }
        if (too_long) *too_long = tl;
        return !tl || too_long != nullptr;
    }
    // Read rest of current line (without the '\n'); false if at EOF with nothing read.
    bool line(std::string& s, size_t maxlen, bool* too_long = nullptr) {
        s.clear();
        int c = peek();
        if (c == -1) return false;
        bool tl = false;
        while ((c = get()) != -1 && c != '\n') {
            if (s.size() < maxlen) s.push_back((char)c); else tl = true;
        }
        if (too_long) *too_long = tl;
        return true;
    }
    bool at_eof_ignoring_ws() {
        int c;
        while ((c = peek()) != -1 && isws(c)) pos++;
        return c == -1;
    }
};

// Strict integer parse: optional sign, 1..18 digits.
inline bool parse_ll(const std::string& s, long long& v) {
    size_t i = 0; bool neg = false;
    if (i < s.size() && (s[i] == '-' || s[i] == '+')) { neg = s[i] == '-'; i++; }
    if (i >= s.size() || s.size() - i > 18) return false;
    long long r = 0;
    for (; i < s.size(); i++) { if (s[i] < '0' || s[i] > '9') return false; r = r * 10 + (s[i] - '0'); }
    v = neg ? -r : r;
    return true;
}

// Fast inline integer read directly from the stream (for big outputs).
// Returns false on EOF or malformed token.
inline bool read_ll(Reader& R, long long& v) {
    int c;
    while ((c = R.peek()) != -1 && Reader::isws(c)) R.pos++;
    if (c == -1) return false;
    bool neg = false;
    if (c == '-' || c == '+') { neg = c == '-'; R.pos++; c = R.peek(); }
    if (c < '0' || c > '9') return false;
    long long r = 0; int digits = 0;
    while ((c = R.peek()) >= '0' && c <= '9') {
        if (++digits > 18) return false;
        r = r * 10 + (c - '0'); R.pos++;
    }
    if (c != -1 && !Reader::isws(c)) return false;
    v = neg ? -r : r;
    return true;
}

// Strict real parse: finite decimal/scientific notation only.
inline bool parse_double(const std::string& s, double& v) {
    if (s.empty() || s.size() > 60) return false;
    for (char ch : s) {
        if (!((ch >= '0' && ch <= '9') || ch == '-' || ch == '+' || ch == '.' || ch == 'e' || ch == 'E')) return false;
    }
    char* end = nullptr;
    v = strtod(s.c_str(), &end);
    if (end != s.c_str() + s.size()) return false;
    if (!std::isfinite(v)) return false;
    return true;
}

// The shared log-band formula used by the statements.
// minimizing objective x with reference a, lower band L (already computed).
inline double log_band_min(double L, double a, double x) {
    if (L <= 60) return std::max(0.0, L);
    double r = a / x;
    return std::min(100.0, 60.0 + std::log(r));
}

}  // namespace ck
