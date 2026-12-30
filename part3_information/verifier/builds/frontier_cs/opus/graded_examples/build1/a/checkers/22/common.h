// Shared helpers for the checkers: robust streaming tokenizer + scoring output.
// Never throws, never reads unbounded tokens into memory.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>

namespace chk {

[[noreturn]] inline void finish(double pts, const std::string &msg) {
    if (!(pts >= 0)) pts = 0;            // also catches NaN
    if (pts > 100) pts = 100;
    std::string m = msg;
    for (char &c : m) if ((unsigned char)c < 32 || (unsigned char)c > 126) c = '?';
    if (m.size() > 400) m = m.substr(0, 400) + "...";
    printf("%s\n", m.c_str());
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}
[[noreturn]] inline void fail(const std::string &msg) { finish(0, "WRONG: " + msg); }

// Buffered byte reader over a FILE*.
class Reader {
    FILE *f = nullptr;
    static const size_t BUF = 1 << 16;
    std::vector<unsigned char> buf;
    size_t pos = 0, len = 0;
    bool eof = false;
    bool fill() {
        if (eof || !f) return false;
        len = fread(buf.data(), 1, BUF, f);
        pos = 0;
        if (len == 0) { eof = true; return false; }
        return true;
    }
public:
    long long line = 1;
    Reader() : buf(BUF) {}
    bool open(const char *path) { f = fopen(path, "rb"); return f != nullptr; }
    ~Reader() { if (f) fclose(f); }
    // -1 at EOF
    int peek() { if (pos >= len && !fill()) return -1; return buf[pos]; }
    int get() { if (pos >= len && !fill()) return -1; int c = buf[pos++]; if (c == '\n') line++; return c; }
    static bool isSpace(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }
    void skipSpaces() { int c; while ((c = peek()) != -1 && isSpace(c)) get(); }
    // Reads next whitespace-delimited token. Returns false at EOF (no token).
    // Tokens longer than maxLen are truncated, and *tooLong is set.
    bool token(std::string &s, size_t maxLen = 64, bool *tooLong = nullptr) {
        s.clear();
        if (tooLong) *tooLong = false;
        skipSpaces();
        int c = peek();
        if (c == -1) return false;
        while ((c = peek()) != -1 && !isSpace(c)) {
            if (s.size() < maxLen) s.push_back((char)c);
            else if (tooLong) *tooLong = true;
            get();
        }
        return true;
    }
    bool seekEof() { skipSpaces(); return peek() == -1; }
    // Reads a raw line (without the trailing '\n'; a trailing '\r' is stripped).
    // Returns false if at EOF before any char. Lines longer than maxLen are truncated, *tooLong set.
    bool readLine(std::string &s, size_t maxLen, bool *tooLong = nullptr) {
        s.clear();
        if (tooLong) *tooLong = false;
        int c = peek();
        if (c == -1) return false;
        while ((c = get()) != -1 && c != '\n') {
            if (s.size() < maxLen) s.push_back((char)c);
            else if (tooLong) *tooLong = true;
        }
        if (!s.empty() && s.back() == '\r' && !(tooLong && *tooLong)) s.pop_back();
        return true;
    }
};

// Strict integer parsing: optional '-', then 1..19 digits.  ('+' accepted too.)
inline bool parseInt(const std::string &s, long long &v) {
    if (s.empty() || s.size() > 20) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-' || s[0] == '+') { neg = s[0] == '-'; i = 1; }
    if (i >= s.size()) return false;
    if (s.size() - i > 18) {
        // allow leading zeros of very long numbers only if value fits
        size_t j = i; while (j < s.size() - 1 && s[j] == '0') j++;
        if (s.size() - j > 18) return false;
    }
    long long r = 0;
    for (; i < s.size(); i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        r = r * 10 + (s[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

inline bool parseDouble(const std::string &s, double &v) {
    if (s.empty() || s.size() > 400) return false;
    for (char c : s) {
        if (!((c >= '0' && c <= '9') || c == '.' || c == '-' || c == '+' || c == 'e' || c == 'E')) return false;
    }
    char *end = nullptr;
    v = strtod(s.c_str(), &end);
    if (end != s.c_str() + s.size()) return false;
    if (!std::isfinite(v)) return false;
    return true;
}

// Read an integer token within [lo,hi]; fails the submission with a message otherwise.
inline long long readInt(Reader &r, long long lo, long long hi, const char *what) {
    std::string t;
    if (!r.token(t, 40)) fail(std::string("unexpected end of output while reading ") + what);
    long long v;
    if (!parseInt(t, v)) fail(std::string("malformed integer for ") + what + ": '" + t + "'");
    if (v < lo || v > hi) fail(std::string(what) + " out of range: " + t);
    return v;
}
inline double readReal(Reader &r, const char *what) {
    std::string t;
    if (!r.token(t, 400)) fail(std::string("unexpected end of output while reading ") + what);
    double v;
    if (!parseDouble(t, v)) fail(std::string("malformed real for ") + what + ": '" + t + "'");
    return v;
}

// --- Scoring helpers -------------------------------------------------------------
// Minimisation, generic: given low-band value Lx (already computed), objective x>0, reference a>0.
inline double scoreMinGeneric(double Lx, double x, double a) {
    if (x == 0) return 100.0;
    if (Lx <= 60) return std::max(0.0, Lx);
    return std::min(100.0, 60.0 + std::log(a / x));
}
inline double scoreMaxGeneric(double Lx, double x, double a) {
    if (Lx <= 60) return std::max(0.0, Lx);
    if (!(x > 0) || !(a > 0)) return std::max(0.0, std::min(60.0, Lx));
    return std::min(100.0, 60.0 + std::log(x / a));
}

} // namespace chk
