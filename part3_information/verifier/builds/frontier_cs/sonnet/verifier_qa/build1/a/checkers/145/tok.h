// Shared helpers for all checkers (copied verbatim next to every check.cpp).
//  - streaming whitespace tokenizer (bounded memory, bounded token length)
//  - strict integer / real parsing
//  - CPU guard (prints "POINTS 0" and exits if the checker itself runs too long)
//  - fail()/finish() helpers that always end stdout with a POINTS line
#pragma once
#include <bits/stdc++.h>
#include <unistd.h>
#include <signal.h>
#include <sys/time.h>
using namespace std;

static void guard_handler(int) {
    const char m[] = "\nGUARD: checker CPU limit hit\nPOINTS 0\n";
    ssize_t r = write(1, m, sizeof(m) - 1);
    (void)r;
    _exit(0);
}
static void install_guard(double cpu_sec = 8.5) {
    signal(SIGPROF, guard_handler);
    itimerval it;
    memset(&it, 0, sizeof(it));
    it.it_value.tv_sec = (long)cpu_sec;
    it.it_value.tv_usec = (long)((cpu_sec - (long)cpu_sec) * 1e6);
    setitimer(ITIMER_PROF, &it, nullptr);
}

static void finish(double pts, const string& msg0 = "") {
    if (!(pts >= 0)) pts = 0;   // also catches NaN
    if (pts > 100) pts = 100;
    string msg = msg0;
    for (auto& ch : msg) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (msg.size() > 300) msg.resize(300);
    if (!msg.empty()) printf("%s\n", msg.c_str());
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}
static void fail(const string& msg) { finish(0, "INVALID: " + msg); }
// grader-side problem (bad reference/input): no POINTS line, non-zero exit
static void grader_failure(const string& msg) {
    fprintf(stderr, "GRADER FAILURE: %s\n", msg.c_str());
    printf("GRADER FAILURE: %s\n", msg.c_str());
    fflush(stdout);
    exit(3);
}

static inline bool is_ws(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }

struct Reader {
    FILE* f = nullptr;
    vector<char> buf;
    size_t p = 0, n = 0;
    bool eof = false;
    explicit Reader(const char* path) {
        f = fopen(path, "rb");
        buf.resize(1 << 16);
        if (!f) eof = true;
    }
    ~Reader() { if (f) fclose(f); }
    bool opened() const { return f != nullptr; }
    int get() {
        if (p == n) {
            if (eof) return -1;
            n = fread(buf.data(), 1, buf.size(), f);
            p = 0;
            if (n == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[p++];
    }
    int peek() {
        if (p == n) {
            if (eof) return -1;
            n = fread(buf.data(), 1, buf.size(), f);
            p = 0;
            if (n == 0) { eof = true; return -1; }
        }
        return (unsigned char)buf[p];
    }
    // Reads next whitespace-separated token. Returns false at EOF.
    // Tokens longer than maxlen are consumed completely and flagged (s holds a truncated prefix).
    bool token(string& s, bool& tooLong, size_t maxlen = 64) {
        s.clear();
        tooLong = false;
        int c;
        while ((c = get()) != -1 && is_ws(c)) {}
        if (c == -1) return false;
        while (c != -1 && !is_ws(c)) {
            if (s.size() < maxlen) s.push_back((char)c);
            else tooLong = true;
            c = get();
        }
        return true;
    }
    // true iff only whitespace remains
    bool only_ws_left() {
        int c;
        while ((c = get()) != -1) if (!is_ws(c)) return false;
        return true;
    }
};

// strict integer: [+-]?[0-9]{1,18}
static bool parse_ll(const string& s, long long& v) {
    size_t i = 0;
    bool neg = false;
    if (i < s.size() && (s[i] == '+' || s[i] == '-')) { neg = s[i] == '-'; i++; }
    if (i >= s.size() || s.size() - i > 18) return false;
    long long r = 0;
    for (; i < s.size(); i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        r = r * 10 + (s[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}
// strict real: [+-]?digits[.digits]?([eE][+-]?digits)? (no hex, nan, inf)
static bool parse_real(const string& s, double& v) {
    if (s.empty() || s.size() > 60) return false;
    size_t i = 0;
    if (s[i] == '+' || s[i] == '-') i++;
    size_t d = 0;
    while (i < s.size() && isdigit((unsigned char)s[i])) { i++; d++; }
    if (i < s.size() && s[i] == '.') {
        i++;
        while (i < s.size() && isdigit((unsigned char)s[i])) { i++; d++; }
    }
    if (d == 0) return false;
    if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
        i++;
        if (i < s.size() && (s[i] == '+' || s[i] == '-')) i++;
        size_t e = 0;
        while (i < s.size() && isdigit((unsigned char)s[i])) { i++; e++; }
        if (e == 0) return false;
    }
    if (i != s.size()) return false;
    char* end = nullptr;
    v = strtod(s.c_str(), &end);
    if (end != s.c_str() + s.size()) return false;
    if (!std::isfinite(v)) return false;
    return true;
}

// token-based integer reader for contestant output; any problem -> fail()
struct IntIn {
    Reader& r;
    string t;
    explicit IntIn(Reader& rr) : r(rr) {}
    // returns false on EOF, fail()s on malformed token
    bool next(long long& v) {
        bool tl;
        if (!r.token(t, tl, 32)) return false;
        if (tl || !parse_ll(t, v)) fail("malformed integer token '" + t.substr(0, 20) + "'");
        return true;
    }
    long long need(const char* what) {
        long long v;
        if (!next(v)) fail(string("unexpected end of output while reading ") + what);
        return v;
    }
};
