// Safe streaming token reader for checkers: never crashes on malformed / huge input.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <cmath>
#include <cstdint>
#include <cerrno>

struct TokReader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    char buf[BUFSZ];
    size_t len = 0, pos = 0;
    bool eof = false;
    explicit TokReader(const char* path) { f = fopen(path, "rb"); if (!f) eof = true; }
    ~TokReader() { if (f) fclose(f); }
    inline int peekc() {
        if (pos == len) {
            if (eof) return -1;
            len = fread(buf, 1, BUFSZ, f); pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos];
    }
    inline int getc_() { int c = peekc(); if (c >= 0) pos++; return c; }
    static inline bool isws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() { int c; while ((c = peekc()) >= 0 && isws(c)) pos++; }
    // read a token of at most maxlen chars; returns false at EOF. Longer tokens are truncated (flag set).
    bool token(std::string& s, size_t maxlen = 64, bool* toolong = nullptr) {
        skipws(); s.clear(); int c;
        if (peekc() < 0) return false;
        bool tl = false;
        while ((c = peekc()) >= 0 && !isws(c)) { if (s.size() < maxlen) s.push_back((char)c); else tl = true; pos++; }
        if (toolong) *toolong = tl;
        return true;
    }
    // read an integer token strictly (optional sign, digits only, fits in int64 with |v| <= 4e18)
    bool readInt(long long& v) {
        skipws();
        int c = peekc(); if (c < 0) return false;
        bool neg = false; if (c == '-' || c == '+') { neg = (c == '-'); pos++; c = peekc(); }
        if (c < '0' || c > '9') return false;
        unsigned long long x = 0; int nd = 0;
        while ((c = peekc()) >= '0' && c <= '9') { x = x * 10 + (c - '0'); pos++; if (++nd > 18) return false; }
        if (c >= 0 && !isws(c)) return false;  // garbage glued to number
        v = neg ? -(long long)x : (long long)x; return true;
    }
    bool readDouble(double& v) {
        std::string s; bool tl;
        if (!token(s, 100, &tl) || tl) return false;
        char* end; errno = 0; v = strtod(s.c_str(), &end);
        if (*end != 0 || end == s.c_str()) return false;
        if (!std::isfinite(v)) return false;
        return true;
    }
    bool atEOF() { skipws(); return peekc() < 0; }
    // read a full line (without '\n'); strips '\r'. returns false at EOF with nothing read.
    bool line(std::string& s, size_t maxlen = 1 << 20, bool* toolong = nullptr) {
        s.clear(); int c; bool any = false, tl = false;
        while ((c = peekc()) >= 0) {
            any = true; pos++;
            if (c == '\n') break;
            if (s.size() < maxlen) s.push_back((char)c); else tl = true;
        }
        if (!s.empty() && s.back() == '\r') s.pop_back();
        if (toolong) *toolong = tl;
        return any;
    }
};

static inline void emit_points(double p) {
    if (!(p >= 0)) p = 0; if (p > 100) p = 100;
    printf("POINTS %.6f\n", p); fflush(stdout); exit(0);
}
