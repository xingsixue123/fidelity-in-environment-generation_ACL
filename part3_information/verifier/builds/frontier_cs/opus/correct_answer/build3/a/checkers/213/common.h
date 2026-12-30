// Shared helpers for the checkers: robust streaming token reader and score output.
// Every checker prints "POINTS <x>" as the last line of stdout, x in [0,100].
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <cstdint>
#include <cerrno>

static inline void emit_points(double p, const char* msg = nullptr) {
    if (!(p == p)) p = 0;           // NaN -> 0
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    if (msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    fflush(stdout);
}

[[noreturn]] static inline void finish(double p, const char* msg = nullptr) {
    emit_points(p, msg);
    std::_Exit(0);
}

[[noreturn]] static inline void reject(const std::string& why) {
    std::string m = "INVALID: " + why;
    finish(0, m.c_str());
}

// Streaming reader over a file. Never reads more than needed; tokens are capped in length.
struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    char buf[BUFSZ];
    size_t pos = 0, len = 0;
    bool eof = false;
    long long line = 1;

    bool open(const char* path) {
        f = fopen(path, "rb");
        return f != nullptr;
    }
    // peek next byte, -1 on EOF
    inline int peek() {
        if (pos < len) return (unsigned char)buf[pos];
        if (eof || !f) return -1;
        len = fread(buf, 1, BUFSZ, f);
        pos = 0;
        if (len == 0) { eof = true; return -1; }
        return (unsigned char)buf[pos];
    }
    inline int get() {
        int c = peek();
        if (c >= 0) { pos++; if (c == '\n') line++; }
        return c;
    }
    static inline bool isws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skip_ws() { while (true) { int c = peek(); if (c < 0 || !isws(c)) return; get(); } }
    // Reads next whitespace-delimited token. Returns false at EOF. Token longer than maxlen -> returns
    // true with 'toolong' set (the rest of the token is consumed).
    bool token(std::string& out, size_t maxlen = 64, bool* toolong = nullptr) {
        skip_ws();
        out.clear();
        if (toolong) *toolong = false;
        int c = peek();
        if (c < 0) return false;
        while (true) {
            c = peek();
            if (c < 0 || isws(c)) break;
            get();
            if (out.size() < maxlen) out.push_back((char)c);
            else if (toolong) *toolong = true;
        }
        return true;
    }
    bool at_eof_ignoring_ws() { skip_ws(); return peek() < 0; }
    // Read a full line (without the '\n'; a trailing '\r' is removed). Returns false at EOF with nothing read.
    // Lines longer than maxlen are truncated (the remainder is consumed) and *toolong set.
    bool getline(std::string& out, size_t maxlen, bool* toolong = nullptr) {
        out.clear();
        if (toolong) *toolong = false;
        int c = peek();
        if (c < 0) return false;
        while (true) {
            c = get();
            if (c < 0 || c == '\n') break;
            if (out.size() < maxlen) out.push_back((char)c);
            else if (toolong) *toolong = true;
        }
        if (!out.empty() && out.back() == '\r') out.pop_back();
        return true;
    }
};

// Strict integer parse: optional '-' or '+', then 1..18 digits (no leading-zero restriction).
static inline bool parse_ll(const std::string& s, long long& v) {
    if (s.empty() || s.size() > 19) return false;
    size_t i = 0;
    bool neg = false;
    if (s[0] == '-' || s[0] == '+') { neg = (s[0] == '-'); i = 1; }
    if (i >= s.size()) return false;
    if (s.size() - i > 18) return false;
    long long r = 0;
    for (; i < s.size(); i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        r = r * 10 + (s[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

// Strict real parse: accepts usual decimal / scientific forms; rejects nan/inf/hex.
static inline bool parse_double(const std::string& s, double& v) {
    if (s.empty() || s.size() > 60) return false;
    for (char ch : s) {
        if (!((ch >= '0' && ch <= '9') || ch == '-' || ch == '+' || ch == '.' || ch == 'e' || ch == 'E')) return false;
    }
    char* end = nullptr;
    errno = 0;
    v = strtod(s.c_str(), &end);
    if (end != s.c_str() + s.size()) return false;
    if (!std::isfinite(v)) return false;
    return true;
}

// Read the next token as integer in [lo, hi]; reject with message otherwise.
static inline long long read_int(Reader& r, long long lo, long long hi, const char* what) {
    std::string t;
    if (!r.token(t, 40)) reject(std::string("unexpected end of output while reading ") + what);
    long long v;
    if (!parse_ll(t, v)) reject(std::string("malformed integer for ") + what + ": '" + t.substr(0, 30) + "'");
    if (v < lo || v > hi) reject(std::string(what) + " out of range: " + std::to_string(v));
    return v;
}

// Points of the common "lower band / logarithmic upper band" form.
// low: lower-band points; ratio r: improvement factor (>0). Returns P.
static inline double band_points(double low, double r) {
    if (low <= 60.0) return low < 0 ? 0 : low;
    double p = 60.0 + std::log(r);
    if (p > 100) p = 100;
    if (p < 60) p = 60;  // cannot happen when low>60 is consistent with r>=1, kept for safety
    return p;
}
