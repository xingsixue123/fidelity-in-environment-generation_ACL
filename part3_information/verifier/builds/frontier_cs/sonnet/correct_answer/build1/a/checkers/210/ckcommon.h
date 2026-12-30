// Shared helpers for the checkers (copied next to every check.cpp).
#pragma once
#include <bits/stdc++.h>

// Streaming whitespace-token reader with a byte cap (so that huge / adversarial outputs cannot exhaust memory).
struct Reader {
    FILE* f = nullptr;
    static const size_t BS = 1 << 16;
    char buf[BS];
    size_t pos = 0, len = 0;
    unsigned long long total = 0, cap = ~0ULL;
    bool overflow = false;  // hit the byte cap
    bool open(const char* path, unsigned long long capBytes = ~0ULL) {
        f = fopen(path, "rb");
        cap = capBytes;
        return f != nullptr;
    }
    ~Reader() { if (f) fclose(f); }
    inline int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, BS, f);
            pos = 0;
            if (len == 0) return -1;
        }
        if (total >= cap) { overflow = true; return -1; }
        total++;
        return (unsigned char)buf[pos++];
    }
    inline int peek() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, BS, f);
            pos = 0;
            if (len == 0) return -1;
        }
        if (total >= cap) { overflow = true; return -1; }
        return (unsigned char)buf[pos];
    }
    static inline bool isSpace(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipWs() { while (true) { int c = peek(); if (c == -1 || !isSpace(c)) return; get(); } }
    // reads a token (non-whitespace run) of at most maxLen chars; false on EOF or too-long token
    bool token(std::string& s, size_t maxLen = 64) {
        skipWs();
        s.clear();
        int c = peek();
        if (c == -1) return false;
        while (true) {
            c = peek();
            if (c == -1 || isSpace(c)) break;
            if (s.size() >= maxLen) return false;
            s.push_back((char)get());
        }
        return true;
    }
    // strict integer token: [-]digits, at most 18 digits
    bool readInt(long long& v) {
        skipWs();
        int c = peek();
        if (c == -1) return false;
        bool neg = false;
        if (c == '-') { neg = true; get(); c = peek(); }
        if (c < '0' || c > '9') return false;
        long long x = 0; int nd = 0;
        while (true) {
            c = peek();
            if (c < '0' || c > '9') break;
            if (++nd > 18) return false;
            x = x * 10 + (get() - '0');
        }
        if (c != -1 && !isSpace(c)) return false;  // trailing garbage glued to the number
        v = neg ? -x : x;
        return true;
    }
    // real number token (decimal / scientific); rejects nan / inf
    bool readDouble(double& v) {
        std::string s;
        if (!token(s, 64)) return false;
        const char* b = s.c_str();
        char* e = nullptr;
        // only digits . + - e E allowed
        for (char ch : s) if (!(isdigit((unsigned char)ch) || ch == '.' || ch == '+' || ch == '-' || ch == 'e' || ch == 'E')) return false;
        v = strtod(b, &e);
        if (e == b || *e != 0) return false;
        if (!std::isfinite(v)) return false;
        return true;
    }
    // reads one line (without '\n', '\r' stripped); returns false at EOF with nothing read
    bool line(std::string& s, size_t maxLen = 1 << 20) {
        s.clear();
        int c = peek();
        if (c == -1) return false;
        bool tooLong = false;
        while (true) {
            c = get();
            if (c == -1 || c == '\n') break;
            if (s.size() < maxLen) s.push_back((char)c); else tooLong = true;
        }
        while (!s.empty() && s.back() == '\r') s.pop_back();
        if (tooLong) s.assign(maxLen + 1, '?');  // marker: caller sees an over-long line
        return true;
    }
};

[[noreturn]] inline void finish(double pts, const std::string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\n", msg.c_str());
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}

// the common "logarithmic upper band" used by the statements
inline double logBand(double lowerBandValue, double ratioAOverX) {
    // lowerBandValue = L(x); if L <= 60 keep it; otherwise 60 + ln(r), capped at 100
    if (lowerBandValue <= 60.0) return std::max(0.0, lowerBandValue);
    return std::min(100.0, 60.0 + std::log(ratioAOverX));
}
