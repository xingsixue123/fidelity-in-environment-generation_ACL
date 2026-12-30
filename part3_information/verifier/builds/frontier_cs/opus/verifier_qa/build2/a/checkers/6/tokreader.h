// Shared streaming token reader for checkers (robust to huge / malformed output).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <string>
#include <algorithm>

struct TokReader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    char buf[BUFSZ];
    size_t len = 0, pos = 0;
    bool eof = false;
    bool ok = true;            // false if file could not be opened
    explicit TokReader(const char* path) {
        f = fopen(path, "rb");
        if (!f) { ok = false; eof = true; }
    }
    ~TokReader() { if (f) fclose(f); }
    int peekc() {
        if (pos < len) return (unsigned char)buf[pos];
        if (eof) return -1;
        len = fread(buf, 1, BUFSZ, f); pos = 0;
        if (len == 0) { eof = true; return -1; }
        return (unsigned char)buf[pos];
    }
    int getc_() { int c = peekc(); if (c >= 0) pos++; return c; }
    static bool isws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }
    void skipws() { while (true) { int c = peekc(); if (c < 0 || !isws(c)) return; pos++; } }
    // Reads next whitespace-separated token. Returns false at EOF.
    // Tokens longer than maxlen are truncated in `out` and `toolong` is set (callers treat as invalid).
    bool token(std::string& out, size_t maxlen = 64, bool* toolong = nullptr) {
        skipws(); out.clear();
        if (toolong) *toolong = false;
        int c = peekc(); if (c < 0) return false;
        while (true) {
            c = peekc(); if (c < 0 || isws(c)) break;
            pos++;
            if (out.size() < maxlen) out.push_back((char)c); else if (toolong) *toolong = true;
        }
        return true;
    }
    // Strict integer: optional sign, 1..19 digits. Returns false on EOF/malformed/overflow.
    bool readInt(long long& v) {
        std::string t; bool tl;
        if (!token(t, 40, &tl) || tl) return false;
        return parseInt(t, v);
    }
    static bool parseInt(const std::string& t, long long& v) {
        size_t i = 0; bool neg = false;
        if (i < t.size() && (t[i] == '-' || t[i] == '+')) { neg = t[i] == '-'; i++; }
        if (i >= t.size()) return false;
        size_t nd = t.size() - i;
        if (nd > 18) {   // allow leading zeros but cap magnitude
            size_t j = i; while (j < t.size() && t[j] == '0') j++;
            if (t.size() - j > 18) return false;
        }
        long long r = 0;
        for (; i < t.size(); i++) { if (t[i] < '0' || t[i] > '9') return false; r = r * 10 + (t[i] - '0'); }
        v = neg ? -r : r; return true;
    }
    // Real number: decimal / scientific notation only (no nan/inf/hex). Must be finite.
    bool readReal(double& v) {
        std::string t; bool tl;
        if (!token(t, 400, &tl) || tl) return false;
        return parseReal(t, v);
    }
    static bool parseReal(const std::string& t, double& v) {
        size_t i = 0, n = t.size();
        if (i < n && (t[i] == '-' || t[i] == '+')) i++;
        size_t digits = 0;
        while (i < n && t[i] >= '0' && t[i] <= '9') { i++; digits++; }
        if (i < n && t[i] == '.') { i++; while (i < n && t[i] >= '0' && t[i] <= '9') { i++; digits++; } }
        if (digits == 0) return false;
        if (i < n && (t[i] == 'e' || t[i] == 'E')) {
            i++; if (i < n && (t[i] == '-' || t[i] == '+')) i++;
            size_t ed = 0; while (i < n && t[i] >= '0' && t[i] <= '9') { i++; ed++; }
            if (ed == 0) return false;
        }
        if (i != n) return false;
        char* end = nullptr; v = strtod(t.c_str(), &end);
        if (!end || *end != '\0') return false;
        return std::isfinite(v);
    }
    // True if only whitespace remains.
    bool atEndOnlyWs() { skipws(); return peekc() < 0; }
};

// Score helpers
static inline double clamp100(double p) { if (!(p == p)) return 0; if (p < 0) return 0; if (p > 100) return 100; return p; }
static inline void emitPoints(double p) { printf("POINTS %.6f\n", clamp100(p)); fflush(stdout); }
// Minimising objective with lower band L(x): P = 100 if x==0; L if L<=60; else min(100, 60+ln(a/x)).
static inline double scoreMinimize(double x, double a, double Lx) {
    if (x == 0) return 100.0;
    if (Lx <= 60) return Lx < 0 ? 0 : Lx;
    return std::min(100.0, 60.0 + std::log(a / x));
}
