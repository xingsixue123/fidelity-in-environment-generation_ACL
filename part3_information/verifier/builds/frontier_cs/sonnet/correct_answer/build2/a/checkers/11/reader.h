// Small buffered, defensive token reader shared by the checkers (copied next to each check.cpp).
#pragma once
#include <bits/stdc++.h>

struct Reader {
    FILE* f = nullptr;
    static const size_t BUFSZ = 1 << 16;
    char buf[BUFSZ];
    size_t pos = 0, len = 0;
    bool eof = false;
    size_t total = 0, limit = (size_t)1 << 28; // refuse to read more than 256 MiB
    bool overflow = false;

    explicit Reader(const char* path, size_t lim = (size_t)1 << 28) {
        f = fopen(path, "rb");
        limit = lim;
        if (!f) eof = true;
    }
    ~Reader() { if (f) fclose(f); }
    bool opened() const { return f != nullptr; }

    int peek() {
        if (pos >= len) {
            if (eof) return -1;
            len = fread(buf, 1, BUFSZ, f);
            pos = 0;
            total += len;
            if (total > limit) { overflow = true; eof = true; len = 0; return -1; }
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos];
    }
    int get() { int c = peek(); if (c >= 0) pos++; return c; }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() { while (true) { int c = peek(); if (c >= 0 && isws(c)) pos++; else break; } }
    // skip spaces/tabs/CR but not newline
    void skipblank() { while (true) { int c = peek(); if (c == ' ' || c == '\t' || c == '\r') pos++; else break; } }
    bool atEOF() { skipws(); return peek() < 0; }

    // read a whitespace-delimited token (max maxlen chars); false on EOF / overlong
    bool token(std::string& s, size_t maxlen = 64) {
        skipws();
        s.clear();
        int c = peek();
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (s.size() >= maxlen) return false;
            s.push_back((char)c);
            pos++;
            c = peek();
        }
        return true;
    }
    // strict integer token: -?[0-9]{1,18}
    bool readInt(long long& v) {
        std::string s;
        if (!token(s, 24)) return false;
        return parseInt(s, v);
    }
    static bool parseInt(const std::string& s, long long& v) {
        size_t i = 0;
        bool neg = false;
        if (i < s.size() && s[i] == '-') { neg = true; i++; }
        if (i >= s.size() || s.size() - i > 18) return false;
        long long r = 0;
        for (; i < s.size(); i++) {
            if (s[i] < '0' || s[i] > '9') return false;
            r = r * 10 + (s[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    bool readDouble(double& v) {
        std::string s;
        if (!token(s, 64)) return false;
        return parseDouble(s, v);
    }
    static bool parseDouble(const std::string& s, double& v) {
        if (s.empty()) return false;
        // allow only digits, sign, '.', 'e', 'E'
        for (char c : s) if (!((c >= '0' && c <= '9') || c == '-' || c == '+' || c == '.' || c == 'e' || c == 'E')) return false;
        char* end = nullptr;
        errno = 0;
        double r = strtod(s.c_str(), &end);
        if (end != s.c_str() + s.size()) return false;
        if (std::isnan(r) || std::isinf(r)) return false;
        v = r;
        return true;
    }
    // read a line (without trailing \n and \r); returns false at EOF with nothing read
    bool getline(std::string& s, size_t maxlen = (size_t)1 << 22) {
        s.clear();
        int c = peek();
        if (c < 0) return false;
        while (true) {
            c = get();
            if (c < 0 || c == '\n') break;
            if (s.size() < maxlen) s.push_back((char)c);
            else { overflow = true; }
        }
        if (!s.empty() && s.back() == '\r') s.pop_back();
        return true;
    }
};

static inline void emit_points(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    fflush(stdout);
}
