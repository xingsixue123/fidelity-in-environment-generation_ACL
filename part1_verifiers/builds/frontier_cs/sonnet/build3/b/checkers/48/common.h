// Shared helpers for the checkers (copied next to every check.cpp).
#pragma once
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg = "") {
    if (!msg.empty()) printf("%s\n", msg.c_str());
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.12f\n", pts);
    fflush(stdout);
    _exit(0);
}
[[noreturn]] static void fail(const string& msg) {
    finish(0, "INVALID: " + msg);
    _exit(0);
}

// Whole-file reader (capped). ok=false if the file cannot be opened.
struct Buf {
    vector<char> d;
    bool ok = false, tooBig = false;
};
static Buf readFile(const char* path, size_t cap) {
    Buf b;
    FILE* f = fopen(path, "rb");
    if (!f) return b;
    b.ok = true;
    // exact allocation when the size is known (avoids vector doubling overshoot)
    long long sz = -1;
    if (fseek(f, 0, SEEK_END) == 0) { sz = ftell(f); fseek(f, 0, SEEK_SET); }
    if (sz >= 0) {
        if ((unsigned long long)sz > cap) { b.tooBig = true; fclose(f); return b; }
        b.d.resize((size_t)sz);
        size_t got = sz ? fread(b.d.data(), 1, (size_t)sz, f) : 0;
        b.d.resize(got);
        fclose(f);
        return b;
    }
    const size_t CH = 1 << 20;
    vector<char> tmp(CH);
    while (true) {
        size_t k = fread(tmp.data(), 1, CH, f);
        if (k == 0) break;
        if (b.d.size() + k > cap) { b.tooBig = true; break; }
        b.d.insert(b.d.end(), tmp.begin(), tmp.begin() + k);
    }
    fclose(f);
    return b;
}

static inline bool isWs(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }

// Whitespace tokenizer over a buffer.
struct Toks {
    const char* p; const char* e;
    Toks(const Buf& b) : p(b.d.data()), e(b.d.data() + b.d.size()) {}
    bool next(string_view& t) {
        while (p < e && isWs(*p)) ++p;
        if (p >= e) return false;
        const char* s = p;
        while (p < e && !isWs(*p)) ++p;
        t = string_view(s, p - s);
        return true;
    }
    bool atEnd() {
        while (p < e && isWs(*p)) ++p;
        return p >= e;
    }
};

// Strict decimal integer: [+-]?digits, fits in int64.
static bool parseInt(string_view t, long long& out) {
    if (t.empty()) return false;
    size_t i = 0; bool neg = false;
    if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
    if (i >= t.size()) return false;
    unsigned long long v = 0;
    for (; i < t.size(); ++i) {
        if (t[i] < '0' || t[i] > '9') return false;
        unsigned d = t[i] - '0';
        if (v > (ULLONG_MAX - d) / 10) return false;
        v = v * 10 + d;
    }
    if (neg) { if (v > (unsigned long long)LLONG_MAX + 1) return false; out = (long long)(0 - v); }
    else { if (v > (unsigned long long)LLONG_MAX) return false; out = (long long)v; }
    return true;
}

// Real number: [+-]?(digits[.digits*]|.digits)([eE][+-]?digits)? ; must be finite.
static bool parseReal(string_view t, double& out) {
    size_t i = 0, n = t.size();
    if (n == 0 || n > 400) return false;
    if (t[i] == '+' || t[i] == '-') ++i;
    size_t d1 = 0, d2 = 0;
    while (i < n && isdigit((unsigned char)t[i])) { ++i; ++d1; }
    if (i < n && t[i] == '.') { ++i; while (i < n && isdigit((unsigned char)t[i])) { ++i; ++d2; } }
    if (d1 + d2 == 0) return false;
    if (i < n && (t[i] == 'e' || t[i] == 'E')) {
        ++i;
        if (i < n && (t[i] == '+' || t[i] == '-')) ++i;
        size_t d3 = 0;
        while (i < n && isdigit((unsigned char)t[i])) { ++i; ++d3; }
        if (d3 == 0) return false;
    }
    if (i != n) return false;
    char buf[408];
    memcpy(buf, t.data(), n); buf[n] = 0;
    char* endp = nullptr;
    double v = strtod(buf, &endp);
    if (endp != buf + n) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// Reference file helper: first token parsed as integer / real, or false.
static bool readRefTokens(const char* path, vector<string>& toks) {
    Buf b = readFile(path, 1 << 20);
    if (!b.ok) return false;
    Toks t(b);
    string_view s;
    while (t.next(s)) toks.emplace_back(s);
    return !toks.empty();
}
