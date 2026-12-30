// Shared helpers for the checkers: robust tokenised reading of (possibly
// adversarial) files, strict number parsing, and the POINTS output.
// Any failure to parse is reported via the Reader's `ok` flag / return values,
// never via a crash.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <climits>
#include <cmath>
#include <string>
#include <vector>

namespace chk {

// Print the final verdict line and exit. Points are clamped to [0,100];
// NaN becomes 0.
[[noreturn]] inline void finish(double pts, const char* msg = nullptr) {
    if (!(pts >= 0)) pts = 0;          // also catches NaN
    if (pts > 100) pts = 100;
    if (msg) printf("%s\n", msg);
    printf("POINTS %.12f\n", pts);
    fflush(stdout);
    exit(0);
}
[[noreturn]] inline void zero(const char* msg) { finish(0.0, msg); }

class Reader {
    FILE* f = nullptr;
    static const size_t BUF = 1 << 16;
    unsigned char buf[BUF];
    size_t len = 0, pos = 0;
    bool eof_ = false;
    int fill() {
        if (eof_ || !f) return 0;
        len = fread(buf, 1, BUF, f);
        pos = 0;
        if (len == 0) eof_ = true;
        return (int)len;
    }
    int peekc() {
        if (pos >= len && !fill()) return -1;
        return buf[pos];
    }
    int getc_() {
        if (pos >= len && !fill()) return -1;
        return buf[pos++];
    }
    static bool ws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }

public:
    explicit Reader(const char* path) { f = fopen(path, "rb"); }
    ~Reader() { if (f) fclose(f); }
    bool opened() const { return f != nullptr; }

    // Skip whitespace; true if a non-whitespace char follows.
    bool hasToken() {
        int c;
        while ((c = peekc()) != -1 && ws(c)) pos++;
        return c != -1;
    }
    // Read next whitespace-separated token. Returns false at EOF or if the
    // token is longer than maxLen (token is then consumed anyway).
    bool token(std::string& out, size_t maxLen = 64) {
        out.clear();
        if (!hasToken()) return false;
        int c;
        bool tooLong = false;
        while ((c = peekc()) != -1 && !ws(c)) {
            pos++;
            if (out.size() < maxLen) out.push_back((char)c);
            else tooLong = true;
        }
        return !tooLong;
    }
    // Read rest of current line (without the newline). Returns false at EOF.
    bool line(std::string& out, size_t maxLen) {
        out.clear();
        int c = peekc();
        if (c == -1) return false;
        bool tooLong = false;
        while ((c = getc_()) != -1 && c != '\n') {
            if (out.size() < maxLen) out.push_back((char)c);
            else tooLong = true;
        }
        if (!out.empty() && out.back() == '\r') out.pop_back();
        return !tooLong;
    }

    // Strict integer: optional sign then digits only, within [lo,hi].
    bool readInt(long long& v, long long lo = LLONG_MIN, long long hi = LLONG_MAX) {
        std::string t;
        if (!token(t, 40)) return false;
        return parseInt(t, v) && v >= lo && v <= hi;
    }
    // Finite real number in a standard C format (strtod must consume all).
    bool readReal(double& v) {
        std::string t;
        if (!token(t, 400)) return false;
        return parseReal(t, v);
    }
    static bool parseInt(const std::string& t, long long& v) {
        size_t i = 0;
        bool neg = false;
        if (i < t.size() && (t[i] == '+' || t[i] == '-')) { neg = t[i] == '-'; i++; }
        if (i >= t.size()) return false;
        unsigned long long acc = 0;
        const unsigned long long lim = neg ? (unsigned long long)LLONG_MAX + 1ULL : (unsigned long long)LLONG_MAX;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            unsigned d = t[i] - '0';
            if (acc > (lim - d) / 10) return false;
            acc = acc * 10 + d;
        }
        if (neg) v = (acc == (unsigned long long)LLONG_MAX + 1ULL) ? LLONG_MIN : -(long long)acc;
        else v = (long long)acc;
        return true;
    }
    static bool parseReal(const std::string& t, double& v) {
        if (t.empty()) return false;
        // reject hex floats / inf / nan spelled out: allow only [0-9+-.eE]
        for (char c : t) {
            if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
        }
        const char* s = t.c_str();
        char* end = nullptr;
        v = strtod(s, &end);
        if (end != s + t.size()) return false;
        return std::isfinite(v);
    }
};

// FNV-1a 64-bit hash of a whole file (used to key embedded fallback tables).
inline uint64_t fileHash(const char* path) {
    FILE* f = fopen(path, "rb");
    uint64_t h = 1469598103934665603ULL;
    if (!f) return h;
    static unsigned char b[1 << 16];
    size_t n;
    while ((n = fread(b, 1, sizeof b, f)) > 0)
        for (size_t i = 0; i < n; i++) { h ^= b[i]; h *= 1099511628211ULL; }
    fclose(f);
    return h;
}

}  // namespace chk
