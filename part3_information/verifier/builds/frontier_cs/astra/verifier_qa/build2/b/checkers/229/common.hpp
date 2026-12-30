#pragma once
#include <bits/stdc++.h>
using namespace std;

namespace checker {
struct Invalid {};
inline void require(bool ok) { if (!ok) throw Invalid{}; }

// Streaming, bounded parser. Only the six ASCII whitespace characters separate tokens.
class Output {
    FILE* file;
    static constexpr size_t LIMIT = 64ULL * 1024 * 1024;
    unsigned char buffer[65536];
    size_t pos = 0, end = 0, readBytes = 0;
    int get() {
        if (pos == end) {
            end = fread(buffer, 1, sizeof(buffer), file);
            pos = 0;
            readBytes += end;
            require(readBytes <= LIMIT && !ferror(file));
            if (!end) return EOF;
        }
        return buffer[pos++];
    }
    static bool space(int c) { return c == 32 || (c >= 9 && c <= 13); }
public:
    explicit Output(const char* path) : file(fopen(path, "rb")) { require(file != nullptr); }
    ~Output() { fclose(file); }
    string token(size_t limit = 4096) {
        int c;
        do { c = get(); } while (space(c));
        require(c != EOF);
        string s;
        do {
            require(s.size() < limit);
            s.push_back(char(c));
            c = get();
        } while (c != EOF && !space(c));
        return s;
    }
    long long integer(long long lo = LLONG_MIN, long long hi = LLONG_MAX) {
        string s = token(20);
        size_t i = s[0] == '-' ? 1 : 0;
        bool neg = i != 0;
        require(i < s.size());
        if (s[i] == '0') require(!neg && i + 1 == s.size());
        else require(s[i] >= '1' && s[i] <= '9');
        uint64_t v = 0, cap = uint64_t(LLONG_MAX) + neg;
        for (; i < s.size(); ++i) {
            require(s[i] >= '0' && s[i] <= '9');
            unsigned d = s[i] - '0';
            require(v <= (cap - d) / 10);
            v = v * 10 + d;
        }
        long long result = neg ? (v == (1ULL << 63) ? LLONG_MIN : -static_cast<long long>(v))
                               : static_cast<long long>(v);
        require(result >= lo && result <= hi);
        return result;
    }
    double real() {
        string s = token();
        size_t i = 0, digits = 0;
        if (s[i] == '+' || s[i] == '-') ++i;
        auto digit = [&](size_t j) { return j < s.size() && s[j] >= '0' && s[j] <= '9'; };
        while (digit(i)) { ++i; ++digits; }
        if (i < s.size() && s[i] == '.') {
            ++i;
            while (digit(i)) { ++i; ++digits; }
        }
        require(digits != 0);
        if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
            ++i;
            if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
            size_t start = i;
            while (digit(i)) ++i;
            require(i > start);
        }
        require(i == s.size());
        char* tail;
        double v = strtod(s.c_str(), &tail);
        require(tail == s.c_str() + s.size() && isfinite(v));
        return v;
    }
    void finish() {
        int c;
        while ((c = get()) != EOF) require(space(c));
    }
};

inline long double reference(ifstream& ref) {
    long double value;
    require(bool(ref >> value) && isfinite(value));
    return value;
}
inline long double maximize(long double x, long double a) {
    require(a > 0 && x >= 0);
    return x <= a ? 60 * x / a : min(100.0L, 60 + logl(x / a));
}
inline long double minimize(long double x, long double a) {
    require(a > 0 && x >= 0);
    if (x == 0) return 100;
    return x >= a ? 60 * a / x : min(100.0L, 60 + logl(a / x));
}
inline long double lowerBand(long double low, long double improvement) {
    return low <= 60 ? max(0.0L, low) : min(100.0L, 60 + logl(improvement));
}
template<class F> int run(int argc, char** argv, F solve) {
    long double points = 0;
    try {
        require(argc == 4);
        ifstream input(argv[1]), ref(argv[3]);
        require(input.good());
        Output output(argv[2]);
        points = solve(input, output, ref);
        require(isfinite(points));
        points = max(0.0L, min(100.0L, points));
    } catch (...) { points = 0; }
    // Owner's ratio precision, followed by the environment's required point-scale line.
    cout << fixed << setprecision(12) << "RATIO " << points / 100 << '\n';
    cout << fixed << setprecision(10) << "POINTS " << points << '\n';
    return 0;
}
}
