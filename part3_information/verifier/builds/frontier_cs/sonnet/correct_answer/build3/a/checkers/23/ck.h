// Shared helpers for the checkers: safe file reading, strict tokenizer, scoring output.
#pragma once
#include <bits/stdc++.h>
using namespace std;

// Print the final verdict line and exit. Never returns.
[[noreturn]] static inline void emit(double p, const char* msg = nullptr) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    if (msg) printf("%s\n", msg);
    printf("POINTS %.9g\n", p);
    fflush(stdout);
    _exit(0);
}
[[noreturn]] static inline void fail(const char* msg) { emit(0, msg); }

// Reads at most cap bytes; returns false if the file is missing or larger than cap.
static inline bool readFile(const char* path, string& out, size_t cap) {
    out.clear();
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (out.size() + n > cap) { fclose(f); return false; }
        out.append(buf, n);
    }
    fclose(f);
    return true;
}

struct Tok {
    const char* p; const char* e;
    Tok(const string& s) : p(s.data()), e(s.data() + s.size()) {}
    bool skipWs() { while (p < e && (unsigned char)*p <= ' ') ++p; return p < e; }
    bool atEnd() { skipWs(); return p >= e; }
    // Strict integer: [-]digits, at most 18 digits, followed by whitespace/EOF.
    bool nextInt(long long& v) {
        if (!skipWs()) return false;
        const char* q = p; bool neg = false;
        if (*q == '-') { neg = true; ++q; }
        if (q >= e || *q < '0' || *q > '9') return false;
        int digits = 0; long long x = 0;
        while (q < e && *q >= '0' && *q <= '9') { x = x * 10 + (*q - '0'); ++q; if (++digits > 18) return false; }
        if (q < e && (unsigned char)*q > ' ') return false;
        p = q; v = neg ? -x : x; return true;
    }
    // Raw whitespace-delimited word.
    bool nextWord(string& w) {
        if (!skipWs()) return false;
        const char* q = p;
        while (q < e && (unsigned char)*q > ' ') ++q;
        w.assign(p, q); p = q; return true;
    }
    // Finite decimal real number (digits . e E + -); rejects inf/nan/hex.
    bool nextReal(long double& v) {
        string w; if (!nextWord(w)) return false;
        if (w.size() > 64) return false;
        for (char c : w) if (!(isdigit((unsigned char)c) || c == '+' || c == '-' || c == '.' || c == 'e' || c == 'E')) return false;
        char* endp = nullptr;
        long double x = strtold(w.c_str(), &endp);
        if (endp == w.c_str() || *endp != 0) return false;
        if (!std::isfinite((double)x)) return false;
        v = x; return true;
    }
};
