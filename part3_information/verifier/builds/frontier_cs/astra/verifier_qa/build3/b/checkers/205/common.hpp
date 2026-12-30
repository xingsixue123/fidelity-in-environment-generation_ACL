#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

namespace grading {
struct Invalid {};
inline void require(bool ok) { if (!ok) throw Invalid{}; }

// Bounded, streaming output parser. Inputs and reference files are trusted.
class Output {
    FILE* file = nullptr;
    static constexpr size_t LIMIT = 64ULL * 1024 * 1024;
    char buffer[65536];
    size_t at = 0, size = 0, bytes = 0;
    int get() {
        if (at == size) {
            size = fread(buffer, 1, sizeof(buffer), file);
            at = 0;
            if (!size) { require(!ferror(file)); return EOF; }
            bytes += size;
            require(bytes <= LIMIT);
        }
        return static_cast<unsigned char>(buffer[at++]);
    }
    static bool space(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }
public:
    explicit Output(const char* path) {
        struct stat st{};
        require(stat(path, &st) == 0);
        require(!S_ISREG(st.st_mode) || uint64_t(st.st_size) <= LIMIT);
        file = fopen(path, "rb");
        require(file != nullptr);
    }
    ~Output() { if (file) fclose(file); }
    string token(size_t limit = 1024) {
        int c;
        do { c = get(); } while (space(c));
        require(c != EOF);
        string s;
        while (c != EOF && !space(c)) {
            require(s.size() < limit);
            s.push_back(char(c));
            c = get();
        }
        return s;
    }
    long long integer(long long lo, long long hi) {
        string s = token(20);
        size_t i = s[0] == '-' ? 1 : 0;
        require(i < s.size());
        require(s[i] != '0' || (i == 0 && s.size() == 1));
        __int128 value = 0;
        for (; i < s.size(); ++i) {
            require(s[i] >= '0' && s[i] <= '9');
            value = value * 10 + (s[i] - '0');
        }
        if (s[0] == '-') value = -value;
        require(value >= lo && value <= hi);
        return static_cast<long long>(value);
    }
    double real() {
        string s = token();
        size_t i = 0;
        if (s[i] == '+' || s[i] == '-') ++i;
        size_t digits = 0;
        while (i < s.size() && isdigit(static_cast<unsigned char>(s[i]))) { ++i; ++digits; }
        if (i < s.size() && s[i] == '.') {
            ++i;
            while (i < s.size() && isdigit(static_cast<unsigned char>(s[i]))) { ++i; ++digits; }
        }
        require(digits > 0);
        if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
            ++i;
            if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
            size_t begin = i;
            while (i < s.size() && isdigit(static_cast<unsigned char>(s[i]))) ++i;
            require(i > begin);
        }
        require(i == s.size());
        char* end;
        double x = strtod(s.c_str(), &end);
        require(end == s.c_str() + s.size() && isfinite(x));
        return x;
    }
    void finish() {
        int c;
        do { c = get(); } while (space(c));
        require(c == EOF);
    }
};

inline long double reference(const char* path) {
    ifstream in(path);
    long double r;
    require(bool(in >> r) && isfinite(r));
    return r;
}
inline long double maximize(long double x, long double r) {
    require(r > 0 && x >= 0);
    return x <= r ? 60 * x / r : min(100.L, 60 + logl(x / r));
}
template<class F> int run(int argc, char** argv, F solve) {
    long double points = 0;
    try {
        require(argc == 4);
        ifstream in(argv[1]);
        require(bool(in));
        Output out(argv[2]);
        points = solve(in, out, argv[3]);
        require(isfinite(points));
    } catch (...) { points = 0; }
    points = max(0.L, min(100.L, points));
    cout << fixed << setprecision(10) << "POINTS " << points << '\n';
    return 0;
}
}
