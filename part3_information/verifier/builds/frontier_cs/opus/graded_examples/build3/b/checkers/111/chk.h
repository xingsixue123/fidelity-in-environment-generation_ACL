// Shared helpers for the checkers: a bounded-memory tokenizer that never
// crashes on malformed / huge / binary input, and score printing.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <climits>
#include <string>
#include <vector>
#include <algorithm>

namespace chk {

// Streaming whitespace-separated tokenizer.  Tokens are separated by
// ' ', '\t', '\n', '\r', '\v', '\f'.  Any other byte is part of a token.
struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    char buf[BUFSZ];
    size_t len = 0, pos = 0;
    bool eof = false;

    bool open(const char* path) {
        f = std::fopen(path, "rb");
        eof = (f == nullptr);
        return f != nullptr;
    }
    ~Reader() { if (f) std::fclose(f); }

    inline int peekc() {
        if (pos < len) return (unsigned char)buf[pos];
        if (eof) return -1;
        len = std::fread(buf, 1, BUFSZ, f);
        pos = 0;
        if (len == 0) { eof = true; return -1; }
        return (unsigned char)buf[pos];
    }
    inline int getc_() {
        int c = peekc();
        if (c >= 0) pos++;
        return c;
    }
    static inline bool isws(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }
    // Reads the next token into s.  Returns false at end of file.
    // Tokens longer than maxlen are consumed fully but truncated, and
    // 'overflow' is set so callers can reject them.
    bool overflow = false;
    bool next(std::string& s, size_t maxlen = 64) {
        s.clear();
        overflow = false;
        int c;
        while ((c = peekc()) >= 0 && isws(c)) pos++;
        if (c < 0) return false;
        while ((c = peekc()) >= 0 && !isws(c)) {
            if (s.size() < maxlen) s.push_back((char)c);
            else overflow = true;
            pos++;
        }
        return true;
    }
    // True iff only whitespace remains.
    bool atEOF() {
        int c;
        while ((c = peekc()) >= 0 && isws(c)) pos++;
        return c < 0;
    }
    // Strict integer: optional '-', then 1..19 digits, value within [lo,hi].
    bool readInt(long long& v, long long lo = LLONG_MIN, long long hi = LLONG_MAX) {
        std::string s;
        if (!next(s, 40) || overflow) return false;
        return parseInt(s, v) && v >= lo && v <= hi;
    }
    static bool parseInt(const std::string& s, long long& v) {
        size_t i = 0;
        bool neg = false;
        if (i < s.size() && s[i] == '-') { neg = true; i++; }
        if (i >= s.size()) return false;
        if (s.size() - i > 19) {
            // allow leading zeros beyond 19 chars only if value fits
            size_t j = i;
            while (j + 1 < s.size() && s[j] == '0') j++;
            if (s.size() - j > 19) return false;
            i = j;
        }
        unsigned long long acc = 0;
        for (; i < s.size(); i++) {
            char c = s[i];
            if (c < '0' || c > '9') return false;
            acc = acc * 10 + (unsigned long long)(c - '0');
        }
        if (!neg && acc > (unsigned long long)LLONG_MAX) return false;
        if (neg && acc > (unsigned long long)LLONG_MAX + 1ULL) return false;
        v = neg ? (long long)(0 - acc) : (long long)acc;
        return true;
    }
    // Real number parsed with strtod; must consume the whole token and be finite.
    bool readDouble(double& v) {
        std::string s;
        if (!next(s, 400) || overflow) return false;
        return parseDouble(s, v);
    }
    static bool parseDouble(const std::string& s, double& v) {
        if (s.empty()) return false;
        // reject textual inf/nan and hex floats explicitly
        for (char c : s) {
            if (!((c >= '0' && c <= '9') || c == '-' || c == '+' || c == '.' || c == 'e' || c == 'E'))
                return false;
        }
        char* end = nullptr;
        errno = 0;
        v = std::strtod(s.c_str(), &end);
        if (end != s.c_str() + s.size()) return false;
        if (!std::isfinite(v)) return false;
        return true;
    }
};

inline void finish(double points, const char* msg = "") {
    if (!(points >= 0)) points = 0;   // also catches NaN
    if (points > 100) points = 100;
    if (msg && *msg) std::printf("%s\n", msg);
    std::printf("POINTS %.9f\n", points);
    std::fflush(stdout);
    std::exit(0);
}

inline void reject(const char* msg) { finish(0.0, msg); }

// Logarithmic upper band, maximizing objective: r = x / a.
inline double upperMax(double x, double a) {
    if (!(x > 0) || !(a > 0)) return 0.0;
    double p = 60.0 + std::log(x / a);
    return std::min(100.0, p);
}
// Logarithmic upper band, minimizing objective: r = a / x.
inline double upperMin(double x, double a) {
    if (!(x > 0) || !(a > 0)) return 100.0;
    double p = 60.0 + std::log(a / x);
    return std::min(100.0, p);
}

// Reads the whole (trusted) input or reference file as text tokens.
inline std::vector<std::string> readAllTokens(const char* path, size_t limit = (size_t)-1) {
    std::vector<std::string> out;
    Reader r;
    if (!r.open(path)) return out;
    std::string s;
    while (out.size() < limit && r.next(s, 1 << 20)) out.push_back(s);
    return out;
}

}  // namespace chk
