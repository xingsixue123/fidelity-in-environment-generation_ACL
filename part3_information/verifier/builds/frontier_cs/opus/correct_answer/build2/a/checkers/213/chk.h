// Shared helpers for the checkers: robust streaming tokenizer + result output.
#pragma once
#include <bits/stdc++.h>

namespace chk {

[[noreturn]] inline void finish(double pts, const std::string& msg) {
    if (!(pts == pts)) pts = 0;            // NaN guard
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    std::string m = msg;
    for (char& c : m) if (c == '\n' || c == '\r') c = ' ';
    if (m.size() > 500) m = m.substr(0, 500) + "...";
    printf("%s\nPOINTS %.6f\n", m.c_str(), pts);
    fflush(stdout);
    _exit(0);
}
[[noreturn]] inline void fail(const std::string& msg) { finish(0, "WRONG: " + msg); }

// Streaming whitespace-separated token reader (never loads the whole file).
struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 20;
    std::vector<char> buf;
    size_t len = 0, pos = 0;
    bool eof = false;
    explicit Reader(const char* path) : buf(BUFSZ) { f = fopen(path, "rb"); if (!f) eof = true; }
    ~Reader() { if (f) fclose(f); }
    bool refill() {
        if (eof) return false;
        len = fread(buf.data(), 1, BUFSZ, f); pos = 0;
        if (len == 0) { eof = true; return false; }
        return true;
    }
    int peekc() { if (pos >= len && !refill()) return -1; return (unsigned char)buf[pos]; }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() {
        while (true) {
            if (pos >= len && !refill()) return;
            const char* b = buf.data();
            while (pos < len && isws((unsigned char)b[pos])) pos++;
            if (pos < len) return;
        }
    }
    bool atEof() { skipws(); return peekc() < 0; }
    // Reads the next token. If it is longer than maxlen, reading stops right there and `toolong` is set
    // (callers treat that as malformed output, so the rest of the token is never needed).
    bool token(std::string& s, size_t maxlen = 100, bool* toolong = nullptr) {
        s.clear(); skipws();
        if (toolong) *toolong = false;
        if (peekc() < 0) return false;
        while (true) {
            if (pos >= len && !refill()) break;
            const char* b = buf.data();
            size_t st = pos;
            while (pos < len && !isws((unsigned char)b[pos])) pos++;
            s.append(b + st, pos - st);
            if (s.size() > maxlen) { s.resize(maxlen); if (toolong) *toolong = true; return true; }
            if (pos < len) break;
        }
        return true;
    }
    // Strict integer: optional sign, digits only, value within [lo, hi].
    bool readInt(long long& v, long long lo, long long hi) {
        std::string s; bool tl = false;
        if (!token(s, 30, &tl) || tl) return false;
        return parseInt(s, v) && v >= lo && v <= hi;
    }
    static bool parseInt(const std::string& s, long long& v) {
        size_t i = 0; bool neg = false;
        if (i < s.size() && (s[i] == '+' || s[i] == '-')) { neg = s[i] == '-'; i++; }
        if (i >= s.size() || s.size() - i > 18) return false;
        long long r = 0;
        for (; i < s.size(); i++) { if (s[i] < '0' || s[i] > '9') return false; r = r * 10 + (s[i] - '0'); }
        v = neg ? -r : r; return true;
    }
    // Finite real number in usual decimal / scientific notation.
    bool readReal(long double& v) {
        std::string s; bool tl = false;
        if (!token(s, 200, &tl) || tl) return false;
        return parseReal(s, v);
    }
    static bool parseReal(const std::string& s, long double& v) {
        if (s.empty()) return false;
        for (char c : s) if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
        char* end = nullptr;
        errno = 0;
        v = strtold(s.c_str(), &end);
        if (end != s.c_str() + s.size()) return false;
        if (!std::isfinite((double)v)) return false;
        return true;
    }
};

// Minimisation scoring with lower-band continuation L(x):
//   P = 100 if x == 0; P = L if L <= 60; else min(100, 60 + ln(a / x)).
inline double scoreMin(double x, double a, double L) {
    if (x == 0) return 100;
    if (L <= 60) return std::max(0.0, L);
    return std::min(100.0, 60 + std::log(a / x));
}
// Maximisation scoring: P = L if L <= 60, else min(100, 60 + ln(x / a)).
inline double scoreMax(double x, double a, double L) {
    if (L <= 60) return std::max(0.0, L);
    return std::min(100.0, 60 + std::log(x / a));
}

}  // namespace chk
