#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

struct Invalid {};
inline void require(bool ok) { if (!ok) throw Invalid{}; }

// Streaming, bounded parsing: never allocate in proportion to an output token.
class Reader {
    FILE* f = nullptr;
    char buf[65536];
    size_t pos = 0, len = 0, consumed = 0;
    static constexpr size_t LIMIT = 128ULL << 20;
    int get() {
        if (pos == len) {
            len = fread(buf, 1, sizeof(buf), f); pos = 0;
            if (!len) { require(!ferror(f)); return EOF; }
        }
        require(++consumed <= LIMIT);
        return static_cast<unsigned char>(buf[pos++]);
    }
    static bool space(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
public:
    explicit Reader(const char* path) {
        f = fopen(path, "rb"); require(f != nullptr);
        struct stat st;
        if (fstat(fileno(f), &st) == 0 && S_ISREG(st.st_mode) && st.st_size > (off_t)LIMIT) {
            fclose(f); f = nullptr; throw Invalid{};
        }
    }
    ~Reader() { if (f) fclose(f); }
    Reader(const Reader&) = delete;
    bool token(string& s, size_t max_length=256) {
        s.clear(); int c;
        do { c = get(); } while (space(c));
        if (c == EOF) return false;
        do {
            require(s.size() < max_length); s.push_back(char(c)); c = get();
        } while (c != EOF && !space(c));
        return true;
    }
    string word(size_t max_length=256) { string s; require(token(s,max_length)); return s; }
    long long integer(long long lo = LLONG_MIN, long long hi = LLONG_MAX) {
        string s = word(); size_t p = 0; bool neg = false;
        if (s[p] == '+' || s[p] == '-') { neg = s[p] == '-'; ++p; }
        require(p < s.size());
        unsigned long long v = 0, lim = neg ? (1ULL << 63) : LLONG_MAX;
        for (; p < s.size(); ++p) {
            require(s[p] >= '0' && s[p] <= '9');
            unsigned d = s[p] - '0'; require(v <= (lim - d) / 10); v = v * 10 + d;
        }
        long long z = neg ? (v == (1ULL << 63) ? LLONG_MIN : -static_cast<long long>(v)) : static_cast<long long>(v);
        require(lo <= z && z <= hi); return z;
    }
    double real() {
        string s = word(); char* end;
        double x = strtod(s.c_str(), &end);
        require(end == s.c_str() + s.size() && end != s.c_str() && isfinite(x));
        return x;
    }
    void end() { string s; require(!token(s)); }
};

inline long double max_score(long double x, long double ref) {
    require(ref > 0);
    return x <= ref ? 60 * x / ref : min(100.L, 60 + logl(x / ref));
}
inline long double min_score(long double x, long double ref) {
    require(ref > 0);
    if (x == 0) return 100;
    return x >= ref ? 60 * ref / x : min(100.L, 60 + logl(ref / x));
}
template<class F> int checked_main(int argc, char** argv, F work) {
    long double score = 0;
    try {
        require(argc == 4);
        Reader in(argv[1]), out(argv[2]);
        score = work(in, out, argv[3]);
        require(isfinite(score));
        score = max(0.L, min(100.L, score));
    } catch (...) { score = 0; }
    cout << fixed << setprecision(12) << "POINTS " << score << '\n';
    return 0;
}
