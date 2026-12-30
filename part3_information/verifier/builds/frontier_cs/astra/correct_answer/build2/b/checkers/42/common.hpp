#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;
using i64 = long long;
using ld = long double;
struct Invalid : exception {};
inline void need(bool b) { if (!b) throw Invalid(); }

// Bounded streaming input: neither an oversized token nor trailing garbage can
// cause an unbounded allocation or scan. All numeric tokens must be consumed.
class Reader {
    FILE *f = nullptr;
    static constexpr size_t LIMIT = 128ULL << 20;
    size_t used = 0, pos = 0, end = 0;
    unsigned char buf[65536];
    int get() {
        if (pos == end) {
            end = fread(buf, 1, sizeof(buf), f); pos = 0;
            if (!end) { need(!ferror(f)); return EOF; }
        }
        need(++used <= LIMIT);
        return buf[pos++];
    }
    static bool space(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
public:
    explicit Reader(const char *path) {
        f = fopen(path, "rb"); need(f != nullptr);
        struct stat st;
        if (fstat(fileno(f), &st) || !S_ISREG(st.st_mode) || st.st_size < 0 ||
            (uint64_t)st.st_size > LIMIT) {
            fclose(f); f = nullptr; throw Invalid();
        }
    }
    ~Reader() { if (f) fclose(f); }
    string token(size_t limit = 256) {
        int c; do { c = get(); } while (space(c));
        need(c != EOF);
        string s;
        do { need(s.size() < limit); s += char(c); c = get(); }
        while (c != EOF && !space(c));
        return s;
    }
    i64 integer(i64 lo = LLONG_MIN, i64 hi = LLONG_MAX) {
        string s = token(); size_t p = 0; bool neg = false;
        if (s[p] == '+' || s[p] == '-') { neg = s[p] == '-'; ++p; }
        need(p < s.size());
        uint64_t v = 0, cap = neg ? (1ULL << 63) : uint64_t(LLONG_MAX);
        for (; p < s.size(); ++p) {
            need(s[p] >= '0' && s[p] <= '9');
            unsigned d = s[p] - '0'; need(v <= (cap-d)/10); v = v*10+d;
        }
        i64 x = neg ? (v == (1ULL<<63) ? LLONG_MIN : -i64(v)) : i64(v);
        need(x >= lo && x <= hi); return x;
    }
    double real() {
        string s = token(); char *e = nullptr;
        double x = strtod(s.c_str(), &e);
        need(e == s.c_str()+s.size() && e != s.c_str() && isfinite(x));
        return x;
    }
    void finish() {
        int c; do { c = get(); } while (space(c)); need(c == EOF);
    }
};
inline ld logarithmic(ld low, ld ratio) {
    if (low <= 60) return max((ld)0, low);
    need(ratio > 0 && isfinite(ratio));
    return min((ld)100, 60+logl(ratio));
}
template<class F> int checker(int argc, char **argv, F run) {
    ld p = 0;
    try {
        need(argc == 4);
        Reader in(argv[1]), out(argv[2]);
        p = run(in, out, argv[3]);
        need(isfinite(p)); p = clamp(p, (ld)0, (ld)100);
    } catch (...) { p = 0; }
    cout << fixed << setprecision(12) << "POINTS " << p << '\n';
    return 0;
}
