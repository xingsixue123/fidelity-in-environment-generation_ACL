// Shared helpers for all checkers (master copy lives in tools/common.h; build.sh copies it
// next to every check.cpp so that each checkers/<id>/ directory is self-contained).
//
// Conventions fixed by the environment owner:
//  * contestant output is a whitespace separated token stream (any mix of ' ', \t, \n, \r, \v, \f),
//  * integer tokens: optional '-' then decimal digits, no '+', no leading zeros, no "-0",
//  * real tokens: optional sign, digits, at most one '.', optional e/E exponent; finite only,
//  * anything but whitespace after the last required token => invalid,
//  * the last stdout line is "POINTS <x>" with x printed to ten decimals (ratio = x/100 to 12 decimals).
#pragma once
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef unsigned long long ull;
typedef long double ld;

// ---------------------------------------------------------------- verdict output
static void print_points(double p) {
    if (!(p >= 0.0)) p = 0.0;      // also maps NaN to 0
    if (p > 100.0) p = 100.0;
    printf("POINTS %.10f\n", p);
    fflush(stdout);
}
[[noreturn]] static void finishMsg(double p, const char* fmt, ...) {
    char msg[600];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof msg, fmt, ap);
    va_end(ap);
    printf("%s\n", msg);
    print_points(p);
    exit(0);
}
#define INVALID(...) finishMsg(0.0, "invalid: " __VA_ARGS__)

// ---------------------------------------------------------------- scoring helpers
// maximisation objective x with 60-point reference a (>0): lower band 60*x/a, upper band 60+ln(x/a), cap 100.
static double scoreMax(double x, double a) {
    if (!(a > 0) || !(x > 0)) return 0.0;
    long double L = 60.0L * (long double)x / (long double)a;
    if (L <= 60.0L) return (double)max<long double>(0.0L, L);
    return (double)min<long double>(100.0L, 60.0L + logl((long double)x / (long double)a));
}

// ---------------------------------------------------------------- streaming token reader
static const ull MAX_BYTES_READ = 1ULL << 31;  // hard bound on how much of a contestant file is consumed

static inline bool isWs(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

struct TokenReader {
    FILE* f = nullptr;
    vector<unsigned char> buf;
    size_t pos = 0, lim = 0;
    bool atEof = false, capHit = false;
    ull consumed = 0;
    explicit TokenReader(const char* path) {
        f = fopen(path, "rb");
        buf.resize(1 << 20);
    }
    ~TokenReader() {
        if (f) fclose(f);
    }
    bool ok() const { return f != nullptr; }
    int peekc() {
        if (pos == lim) {
            if (atEof || !f) return -1;
            lim = fread(buf.data(), 1, buf.size(), f);
            pos = 0;
            if (lim == 0) {
                atEof = true;
                return -1;
            }
        }
        return buf[pos];
    }
    void adv() {
        pos++;
        if (++consumed > MAX_BYTES_READ) capHit = true;
    }
    // skips whitespace, true iff a non-whitespace byte is next
    bool skipWs() {
        for (;;) {
            int c = peekc();
            if (c < 0) return false;
            if (!isWs(c)) return true;
            adv();
            if (capHit) return false;
        }
    }
    // true iff only whitespace remains until EOF
    bool onlyWsLeft() { return !skipWs() && !capHit; }
    // 0 ok, 1 no more tokens, 2 token longer than cap-1, 3 byte cap hit
    int token(char* out, size_t cap, size_t& n) {
        n = 0;
        if (!skipWs()) return capHit ? 3 : 1;
        for (;;) {
            int c = peekc();
            if (c < 0 || isWs(c)) break;
            if (n + 1 >= cap) return 2;
            out[n++] = (char)c;
            adv();
            if (capHit) return 3;
        }
        out[n] = 0;
        return 0;
    }
};

enum { RD_OK = 0, RD_EOF = 1, RD_FMT = 2, RD_RANGE = 3 };

static bool intGrammar(const char* b, size_t n, bool& neg, size_t& i0) {
    size_t i = 0;
    neg = false;
    if (n == 0) return false;
    if (b[0] == '-') {
        neg = true;
        i = 1;
    }
    if (i >= n) return false;
    if (b[i] == '0' && n - i > 1) return false;  // leading zero
    for (size_t j = i; j < n; j++)
        if (b[j] < '0' || b[j] > '9') return false;
    if (neg && b[i] == '0') return false;  // "-0"
    i0 = i;
    return true;
}

// plain decimal integer in [lo, hi]
static int readInt(TokenReader& tr, ll lo, ll hi, ll& v) {
    char b[64];
    size_t n;
    int s = tr.token(b, sizeof b, n);
    if (s == 1) return RD_EOF;
    if (s != 0) return RD_FMT;
    bool neg;
    size_t i0;
    if (!intGrammar(b, n, neg, i0)) return RD_FMT;
    if (n - i0 > 18) return RD_RANGE;
    ll x = 0;
    for (size_t j = i0; j < n; j++) x = x * 10 + (b[j] - '0');
    if (neg) x = -x;
    if (x < lo || x > hi) return RD_RANGE;
    v = x;
    return RD_OK;
}

static bool realGrammar(const char* b, size_t n) {
    size_t i = 0;
    if (i < n && (b[i] == '+' || b[i] == '-')) i++;
    size_t d1 = 0, d2 = 0;
    while (i < n && b[i] >= '0' && b[i] <= '9') i++, d1++;
    if (i < n && b[i] == '.') {
        i++;
        while (i < n && b[i] >= '0' && b[i] <= '9') i++, d2++;
    }
    if (d1 + d2 == 0) return false;
    if (i < n && (b[i] == 'e' || b[i] == 'E')) {
        i++;
        if (i < n && (b[i] == '+' || b[i] == '-')) i++;
        size_t d3 = 0;
        while (i < n && b[i] >= '0' && b[i] <= '9') i++, d3++;
        if (d3 == 0) return false;
    }
    return i == n;
}

// real number in decimal / exponent notation, finite
static int readReal(TokenReader& tr, double& v) {
    static char b[4200];
    size_t n;
    int s = tr.token(b, sizeof b, n);
    if (s == 1) return RD_EOF;
    if (s != 0) return RD_FMT;
    if (!realGrammar(b, n)) return RD_FMT;
    char* end = nullptr;
    double x = strtod(b, &end);
    if (!end || *end != 0) return RD_FMT;
    if (!std::isfinite(x)) return RD_RANGE;
    v = x;
    return RD_OK;
}

static const char* rname(int r) {
    switch (r) {
        case RD_EOF: return "output ended early";
        case RD_FMT: return "malformed token";
        case RD_RANGE: return "value out of range";
        default: return "ok";
    }
}

// trusted input files: read all whitespace separated tokens as long long
static bool readInputInts(const char* path, vector<ll>& out, size_t maxTokens = (size_t)1e8) {
    TokenReader tr(path);
    if (!tr.ok()) return false;
    char b[64];
    size_t n;
    while (out.size() < maxTokens) {
        int s = tr.token(b, sizeof b, n);
        if (s == 1) return true;
        if (s != 0) return false;
        char* end;
        out.push_back(strtoll(b, &end, 10));
    }
    return true;
}

// ---------------------------------------------------------------- reference data
static ull fnv1aFile(const char* path) {
    FILE* f = fopen(path, "rb");
    if (!f) return 0;
    ull h = 1469598103934665603ULL;
    vector<unsigned char> buf(1 << 20);
    size_t k;
    while ((k = fread(buf.data(), 1, buf.size(), f)) > 0)
        for (size_t i = 0; i < k; i++) h = (h ^ buf[i]) * 1099511628211ULL;
    fclose(f);
    return h;
}

static vector<string> splitTokens(const string& s) {
    vector<string> r;
    string cur;
    for (char c : s) {
        if (isWs((unsigned char)c)) {
            if (!cur.empty()) r.push_back(cur), cur.clear();
        } else
            cur += c;
    }
    if (!cur.empty()) r.push_back(cur);
    return r;
}

struct RefEntry {
    ull fp;
    const char* txt;
};

// Candidate reference token lists, in priority order:
//   1. the copy built into the checker, keyed by a fingerprint of the exact input file,
//   2. the ref file passed by the environment.
// (1) wins when both exist, so a missing, misrouted or modified ref file cannot change the score of a known
// test; (2) is used for inputs the table does not know.  A disagreement is reported on stdout.
// The caller uses the first candidate that parses and passes its sanity checks.
static vector<vector<string>> refCandidates(const char* inPath, const char* refPath, const RefEntry* tab, size_t tabN) {
    vector<vector<string>> c;
    vector<string> fileTok, tabTok;
    if (tab && tabN) {
        ull fp = fnv1aFile(inPath);
        for (size_t i = 0; i < tabN; i++)
            if (tab[i].fp == fp && tab[i].txt[0]) {
                tabTok = splitTokens(tab[i].txt);
                break;
            }
    }
    if (refPath) {
        FILE* f = fopen(refPath, "rb");
        if (f) {
            string s;
            char b[4096];
            size_t k;
            while ((k = fread(b, 1, sizeof b, f)) > 0 && s.size() < (1 << 20)) s.append(b, k);
            fclose(f);
            fileTok = splitTokens(s);
        }
    }
    if (!tabTok.empty()) {
        if (!fileTok.empty() && fileTok != tabTok) printf("note: ref file differs from the built-in reference; built-in value used\n");
        c.push_back(tabTok);
    }
    if (!fileTok.empty()) c.push_back(fileTok);
    return c;
}

static bool parseDoubleStrict(const string& s, double& v) {
    if (!realGrammar(s.c_str(), s.size())) return false;
    char* end;
    v = strtod(s.c_str(), &end);
    return end && *end == 0 && std::isfinite(v);
}
static bool parseLL(const string& s, ll& v) {
    bool neg;
    size_t i0;
    if (!intGrammar(s.c_str(), s.size(), neg, i0)) return false;
    if (s.size() - i0 > 18) return false;
    ll x = 0;
    for (size_t j = i0; j < s.size(); j++) x = x * 10 + (s[j] - '0');
    v = neg ? -x : x;
    return true;
}
