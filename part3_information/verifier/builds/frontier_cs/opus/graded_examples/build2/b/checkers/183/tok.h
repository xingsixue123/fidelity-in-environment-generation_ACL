// Robust streaming tokenizer for checker input/output files.
// Never reads the whole file into memory; tokens longer than MAXTOK are flagged.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <cerrno>

struct Reader {
    FILE *f = nullptr;
    static const size_t BUF = 1 << 16;
    char buf[BUF];
    size_t len = 0, pos = 0;
    bool eof = false;
    static const size_t MAXTOK = 400;
    std::string tok;
    bool toolong = false;
    explicit Reader(const char *path) { f = path ? std::fopen(path, "rb") : nullptr; if (!f) eof = true; }
    ~Reader() { if (f) std::fclose(f); }
    bool ok() const { return f != nullptr; }
    int getc_() {
        if (pos == len) {
            if (eof) return -1;
            len = std::fread(buf, 1, BUF, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos++];
    }
    int peek_() {
        if (pos == len) {
            if (eof) return -1;
            len = std::fread(buf, 1, BUF, f);
            pos = 0;
            if (len == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[pos];
    }
    static bool ws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    // Reads next whitespace-separated token. Returns false at end of file.
    bool next() {
        int c;
        do { c = getc_(); } while (c != -1 && ws(c));
        if (c == -1) return false;
        tok.clear(); toolong = false;
        while (c != -1 && !ws(c)) {
            if (tok.size() < MAXTOK) tok.push_back((char)c); else toolong = true;
            c = getc_();
        }
        return true;
    }
    // Reads the rest of the current line (used only where line structure matters).
    // True iff only whitespace remains in the file.
    bool atEof() {
        int c;
        while ((c = peek_()) != -1 && ws(c)) getc_();
        return c == -1;
    }
    // Strict integer: optional '-', then digits, no overflow of long long.
    bool readInt(long long &v) {
        if (!next() || toolong) return false;
        const char *s = tok.c_str();
        bool neg = false; size_t i = 0;
        if (s[0] == '-') { neg = true; i = 1; }
        if (s[i] == 0) return false;
        unsigned long long acc = 0;
        for (; s[i]; i++) {
            if (s[i] < '0' || s[i] > '9') return false;
            unsigned d = s[i] - '0';
            if (acc > (9223372036854775807ULL - d) / 10ULL) return false;
            acc = acc * 10 + d;
        }
        v = neg ? -(long long)acc : (long long)acc;
        return true;
    }
    // Strict finite real number in C/C++ format (strtod must consume the whole token).
    bool readDouble(double &v) {
        if (!next() || toolong) return false;
        const char *s = tok.c_str();
        // reject hex floats / inf / nan explicitly
        for (const char *p = s; *p; p++) {
            char c = *p;
            if (!((c >= '0' && c <= '9') || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
        }
        char *end = nullptr; errno = 0;
        v = std::strtod(s, &end);
        if (end == s || *end != 0) return false;
        if (!std::isfinite(v)) return false;
        return true;
    }
    bool readWord(std::string &w) { if (!next() || toolong) return false; w = tok; return true; }
};

static inline void finish(double pts, const char *msg) {
    if (!(pts >= 0)) pts = 0;          // also catches NaN
    if (pts > 100) pts = 100;
    if (msg && *msg) std::printf("%s\n", msg);
    std::printf("POINTS %.6f\n", pts);
    std::fflush(stdout);
    std::exit(0);
}
static inline void zero(const char *msg) { finish(0.0, msg); }
