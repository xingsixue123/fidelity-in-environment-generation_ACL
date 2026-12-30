// Minimal robust token reader for checkers (copied into each checker directory).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <cmath>

struct TokReader {
    std::string buf;
    size_t pos = 0;
    bool tooBig = false;
    bool binary = false;
    // Loads at most cap bytes; sets tooBig if the file is larger. Returns false if unreadable.
    bool load(const char* path, size_t cap) {
        FILE* f = std::fopen(path, "rb");
        if (!f) return false;
        buf.clear();
        const size_t CH = 1 << 16;
        char tmp[1 << 16];
        while (true) {
            size_t r = std::fread(tmp, 1, CH, f);
            if (r == 0) break;
            if (buf.size() + r > cap) { tooBig = true; break; }
            buf.append(tmp, r);
        }
        std::fclose(f);
        for (unsigned char c : buf) if (c == 0) { binary = true; break; }
        return true;
    }
    static bool isSpace(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v'; }
    void skipSpace() { while (pos < buf.size() && isSpace(buf[pos])) pos++; }
    bool eof() { skipSpace(); return pos >= buf.size(); }
    // next whitespace-separated token; returns false at EOF
    bool token(const char*& s, size_t& len) {
        skipSpace();
        if (pos >= buf.size()) return false;
        size_t st = pos;
        while (pos < buf.size() && !isSpace(buf[pos])) pos++;
        s = buf.data() + st; len = pos - st;
        return true;
    }
    // strict integer: [+-]?digits, at most 18 digits
    bool readInt(long long& v) {
        const char* s; size_t len;
        if (!token(s, len)) return false;
        size_t i = 0; bool neg = false;
        if (i < len && (s[i] == '+' || s[i] == '-')) { neg = s[i] == '-'; i++; }
        if (i == len || len - i > 18) return false;
        long long x = 0;
        for (; i < len; i++) {
            if (s[i] < '0' || s[i] > '9') return false;
            x = x * 10 + (s[i] - '0');
        }
        v = neg ? -x : x;
        return true;
    }
    bool readInt(long long& v, long long lo, long long hi) {
        if (!readInt(v)) return false;
        return v >= lo && v <= hi;
    }
};

static inline void finishPoints(double p, const char* msg) {
    if (msg && *msg) std::printf("%s\n", msg);
    if (!(p == p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    std::printf("POINTS %.6f\n", p);
    std::fflush(stdout);
    std::exit(0);
}
