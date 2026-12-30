// Shared helpers for the checkers (copied next to every check.cpp).
#pragma once
#include <bits/stdc++.h>

struct Fail {
    std::string msg;
};
[[noreturn]] inline void fail(const std::string& m) { throw Fail{m}; }

// Buffered byte reader with a bounded token interface.  Never allocates more than
// maxLen bytes per token, so arbitrary garbage cannot blow up memory.
struct Reader {
    FILE* f = nullptr;
    unsigned char buf[1 << 16];
    size_t p = 0, n = 0;
    bool done = false;
    long long consumed = 0;
    explicit Reader(const char* path) { f = fopen(path, "rb"); }
    ~Reader() {
        if (f) fclose(f);
    }
    bool ok() const { return f != nullptr; }
    int peek() {
        if (p == n) {
            if (done || !f) return -1;
            n = fread(buf, 1, sizeof buf, f);
            p = 0;
            if (n == 0) {
                done = true;
                return -1;
            }
        }
        return buf[p];
    }
    int get() {
        int c = peek();
        if (c != -1) {
            p++;
            if (++consumed > 300000000LL) fail("output larger than 300 MB");
        }
        return c;
    }
    static bool isWs(int c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    // skips whitespace, returns false on EOF
    bool skipWs() {
        int c;
        while ((c = peek()) != -1 && isWs(c)) get();
        return peek() != -1;
    }
    bool atEOF() { return !skipWs(); }
    // reads a whitespace delimited token; false on EOF.  fails if longer than maxLen.
    bool token(std::string& s, size_t maxLen = 64) {
        s.clear();
        if (!skipWs()) return false;
        int c;
        while ((c = peek()) != -1 && !isWs(c)) {
            if (s.size() >= maxLen) fail("token too long");
            s.push_back((char)c);
            get();
        }
        return true;
    }
    // integer token: optional '-', digits only, at most 18 digits
    bool readLL(long long& x) {
        if (!skipWs()) return false;
        int c = peek();
        bool neg = false;
        if (c == '-') {
            neg = true;
            get();
        }
        int nd = 0;
        long long v = 0;
        while ((c = peek()) != -1 && c >= '0' && c <= '9') {
            if (nd >= 18) fail("integer too long");
            v = v * 10 + (c - '0');
            nd++;
            get();
        }
        if (nd == 0) fail("expected integer");
        c = peek();
        if (c != -1 && !isWs(c)) fail("malformed integer token");
        x = neg ? -v : v;
        return true;
    }
    long long needLL(const char* what) {
        long long x;
        if (!readLL(x)) fail(std::string("unexpected EOF while reading ") + what);
        return x;
    }
    long long needRange(const char* what, long long lo, long long hi) {
        long long x = needLL(what);
        if (x < lo || x > hi) fail(std::string(what) + " out of range");
        return x;
    }
    // real number token (decimal / scientific notation only), finite
    double needDouble(const char* what) {
        std::string t;
        if (!token(t, 400)) fail(std::string("unexpected EOF while reading ") + what);
        for (char ch : t)
            if (!((ch >= '0' && ch <= '9') || ch == '+' || ch == '-' || ch == '.' || ch == 'e' || ch == 'E'))
                fail(std::string("malformed real number for ") + what);
        char* end = nullptr;
        errno = 0;
        double v = strtod(t.c_str(), &end);
        if (end == t.c_str() || *end != 0) fail(std::string("malformed real number for ") + what);
        if (!std::isfinite(v)) fail(std::string("non-finite number for ") + what);
        return v;
    }
};

inline void printPoints(double p) {
    if (!(p >= 0)) p = 0;  // also catches NaN
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    fflush(stdout);
}

// The common "improvement factor" shape used by most statements:
//   P = min(100, 60 + ln(a/x)) in the upper branch.
inline double upperBranch(double a, double x) {
    double v = 60.0 + std::log(a / x);
    return std::min(100.0, v);
}

template <class F>
int guardedMain(F&& run) {
    try {
        double p = run();
        printPoints(p);
    } catch (Fail& f) {
        printf("invalid: %s\n", f.msg.c_str());
        printPoints(0);
    } catch (std::bad_alloc&) {
        printf("invalid: out of memory\n");
        printPoints(0);
    } catch (std::exception& e) {
        printf("invalid: exception %s\n", e.what());
        printPoints(0);
    } catch (...) {
        printf("invalid: unknown error\n");
        printPoints(0);
    }
    return 0;
}
