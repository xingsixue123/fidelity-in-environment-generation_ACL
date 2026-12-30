#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Invalid {};
inline void require(bool ok) { if (!ok) throw Invalid{}; }

// Bounded streaming: memory use never depends on the size of an output token.
class Reader {
    FILE *f = nullptr;
    size_t bytes = 0;
    static constexpr size_t LIMIT = 64u << 20;
    int get() {
        int c = getc_unlocked(f);
        if (c != EOF && ++bytes > LIMIT) throw Invalid{};
        if (c == EOF && ferror(f)) throw Invalid{};
        return c;
    }
    static bool space(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }
public:
    explicit Reader(const char *path) { f = fopen(path, "rb"); require(f != nullptr); }
    ~Reader() { if (f) fclose(f); }
    Reader(const Reader&) = delete;
    string token(size_t cap = 128) {
        string s;
        int c;
        do { c = get(); } while (space(c));
        require(c != EOF);
        do {
            require(s.size() < cap && c > 0 && c < 128);
            s.push_back(char(c));
            c = get();
        } while (c != EOF && !space(c));
        return s;
    }
    long long integer(long long lo = LLONG_MIN, long long hi = LLONG_MAX) {
        string s = token(); size_t i = 0; bool neg = false;
        if (s[i] == '+' || s[i] == '-') { neg = s[i] == '-'; ++i; }
        require(i < s.size());
        unsigned long long v = 0;
        unsigned long long limit = neg ? (1ull << 63) : LLONG_MAX;
        for (; i < s.size(); ++i) {
            require(s[i] >= '0' && s[i] <= '9');
            unsigned d = s[i] - '0';
            require(v <= (limit-d)/10); v = v*10+d;
        }
        long long x = neg ? (v == (1ull<<63) ? LLONG_MIN : -static_cast<long long>(v)) : static_cast<long long>(v);
        require(x >= lo && x <= hi); return x;
    }
    double real() {
        string s = token(); char *end = nullptr;
        double x = strtod(s.c_str(), &end);
        require(end == s.c_str()+s.size() && isfinite(x)); return x;
    }
    void end() {
        int c;
        do { c = get(); } while (space(c));
        require(c == EOF);
    }
};
inline long double max_score(long double x, long double a) {
    require(a > 0 && x >= 0);
    return x <= a ? 60*x/a : min(100.L, 60+logl(x/a));
}
inline long double min_score(long double x, long double a) {
    require(a > 0 && x >= 0);
    return x == 0 ? 100 : (x >= a ? 60*a/x : min(100.L,60+logl(a/x)));
}
template<class F> int run_checker(int argc, char **argv, F solve) {
    long double score = 0;
    try {
        require(argc == 4);
        score = solve(argv);
        if (!isfinite(score)) score = 0;
        score = max(0.L, min(100.L, score));
    } catch (...) { score = 0; }
    cout << fixed << setprecision(12) << "POINTS " << score << '\n';
    return 0;
}
