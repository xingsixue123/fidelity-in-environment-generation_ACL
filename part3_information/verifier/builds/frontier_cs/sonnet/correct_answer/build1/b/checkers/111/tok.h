// Streaming, robust tokenizer + strict number parsers (shared by several checkers; copied next to each check.cpp)
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <cerrno>
#include <string>

struct Tok {
    FILE* f;
    static const size_t BS = 1 << 16;
    char buf[BS];
    size_t len = 0, pos = 0;
    bool eof = false;
    explicit Tok(FILE* fp) : f(fp) {}
    int gc() {
        if (pos == len) {
            if (eof || !f) return -1;
            len = fread(buf, 1, BS, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos++];
    }
    // Reads next whitespace-separated token. Returns false at EOF. Tokens longer than cap are truncated to cap+1 chars
    // (so that they fail any strict parse) but fully consumed.
    bool next(std::string& out, size_t cap = 64) {
        out.clear();
        int c;
        do { c = gc(); } while (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f');
        if (c < 0) return false;
        while (c >= 0 && !(c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) {
            if (out.size() <= cap) out.push_back((char)c);
            c = gc();
        }
        return true;
    }
    // true if there is any further token
    bool has_more() {
        int c;
        do { c = gc(); } while (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f');
        if (c < 0) return false;
        pos--;  // push back (c was read from the buffer, so pos>0)
        return true;
    }
};

// strict decimal integer: [+-]?digits, no overflow of long long
inline bool parse_ll(const std::string& s, long long& v) {
    size_t i = 0, n = s.size();
    if (n == 0 || n > 20) return false;
    bool neg = false;
    if (s[0] == '+' || s[0] == '-') { neg = s[0] == '-'; i = 1; }
    if (i >= n) return false;
    unsigned long long x = 0;
    for (; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        unsigned d = s[i] - '0';
        if (x > 922337203685477580ULL) return false;
        x = x * 10 + d;
        if (x > 9223372036854775808ULL) return false;
    }
    if (!neg && x > 9223372036854775807ULL) return false;
    v = neg ? (long long)(0 - x) : (long long)x;
    return true;
}

// real number via strtod, whole token consumed, finite
inline bool parse_double(const std::string& s, double& v) {
    if (s.empty() || s.size() > 60) return false;
    const char* p = s.c_str();
    char* end = nullptr;
    errno = 0;
    double d = strtod(p, &end);
    if (end == p || *end != '\0') return false;
    if (!std::isfinite(d)) return false;
    v = d;
    return true;
}
