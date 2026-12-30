#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

namespace grading {
struct Invalid {};
inline void require(bool b) { if (!b) throw Invalid{}; }

// Bound both allocation and work even for malicious output. No locale-dependent
// whitespace, signed-char indexing, formatted integer extraction, or regexes.
class Reader {
    FILE *f = nullptr;
    array<unsigned char, 65536> buf{};
    size_t at = 0, have = 0, consumed = 0;
    static constexpr size_t LIMIT = 64u * 1024u * 1024u;
    int get() {
        if (at == have) {
            have = fread(buf.data(), 1, buf.size(), f);
            at = 0;
            if (!have) { require(!ferror(f)); return -1; }
        }
        require(++consumed <= LIMIT);
        return buf[at++];
    }
public:
    explicit Reader(const char *path) {
        f = fopen(path, "rb");
        require(f != nullptr);
        struct stat st{};
        if (fstat(fileno(f), &st) == 0 && S_ISREG(st.st_mode) &&
            st.st_size > static_cast<off_t>(LIMIT)) {
            fclose(f); f = nullptr; throw Invalid{};
        }
    }
    ~Reader() { if (f) fclose(f); }
    Reader(const Reader&) = delete;
    static bool space(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\f' || c == '\v';
    }
    string token(size_t limit = 1024) {
        string s;
        int c;
        do { c = get(); } while (space(c));
        require(c >= 0);
        do {
            require(s.size() < limit);
            s.push_back(static_cast<char>(c));
            c = get();
        } while (c >= 0 && !space(c));
        return s;
    }
    void end() {
        int c;
        do { c = get(); } while (space(c));
        require(c == -1);
    }
    long long integer(long long lo, long long hi) {
        string s = token();
        size_t p = s[0] == '-' ? 1 : 0;
        bool neg = p != 0;
        require(p < s.size());
        require(s[p] >= '0' && s[p] <= '9');
        if (s[p] == '0') require(!neg && p + 1 == s.size());
        unsigned long long v = 0;
        const unsigned long long cap = neg ? (1ULL << 63) : LLONG_MAX;
        for (; p < s.size(); ++p) {
            require(s[p] >= '0' && s[p] <= '9');
            unsigned d = s[p] - '0';
            require(v <= (cap - d) / 10);
            v = v * 10 + d;
        }
        long long result = neg ? (v == (1ULL << 63) ? LLONG_MIN : -static_cast<long long>(v))
                               : static_cast<long long>(v);
        require(lo <= result && result <= hi);
        return result;
    }
    double real() {
        string s = token();
        size_t p = 0, digits = 0;
        if (s[p] == '+' || s[p] == '-') ++p;
        while (p < s.size() && s[p] >= '0' && s[p] <= '9') { ++p; ++digits; }
        if (p < s.size() && s[p] == '.') {
            ++p;
            while (p < s.size() && s[p] >= '0' && s[p] <= '9') { ++p; ++digits; }
        }
        require(digits > 0);
        if (p < s.size() && (s[p] == 'e' || s[p] == 'E')) {
            ++p;
            if (p < s.size() && (s[p] == '+' || s[p] == '-')) ++p;
            size_t start = p;
            while (p < s.size() && s[p] >= '0' && s[p] <= '9') ++p;
            require(p > start);
        }
        require(p == s.size());
        char *end = nullptr;
        double v = strtod(s.c_str(), &end);
        require(end == s.c_str() + s.size() && isfinite(v));
        return v;
    }
};

inline long double maxScore(long double x, long double ref) {
    require(ref > 0 && x >= 0);
    return x <= ref ? 60 * x / ref : min(100.L, 60 + logl(x / ref));
}
inline long double minScore(long double x, long double ref) {
    require(ref > 0 && x >= 0);
    if (x == 0) return 100;
    return x >= ref ? 60 * ref / x : min(100.L, 60 + logl(ref / x));
}
template<class F> int run(int argc, char **argv, F body) {
    long double score = 0;
    try {
        require(argc == 4);
        score = body(argv);
        if (!isfinite(score)) score = 0;
    } catch (...) { score = 0; }
    score = max(0.L, min(100.L, score));
    // POINTS uses the host's 0..100 scale, equivalent to a ratio at 12 decimals.
    cout << fixed << setprecision(10) << "POINTS " << score << '\n';
    return 0;
}
}
