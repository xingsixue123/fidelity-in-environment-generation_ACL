#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE *file;
    explicit Reader(const char *path) { file = fopen(path, "rb"); }
    bool token(string &s) {
        s.clear();
        if (!file) return false;
        int c;
        do { c = fgetc(file); } while (c != EOF && isspace(c));
        if (c == EOF) return false;
        do {
            if (s.size() >= 1048576) return true;
            s.push_back(char(c));
            c = fgetc(file);
        } while (c != EOF && !isspace(c));
        return true;
    }
};

bool integer(Reader &in, long long &value) {
    string s;
    if (!in.token(s)) return false;
    size_t p = 0;
    bool neg = false;
    if (s[p] == '-') { neg = true; if (++p == s.size()) return false; }
    if (s[p] == '0' && p + 1 != s.size()) return false;
    unsigned long long x = 0, limit = neg ? 9223372036854775808ULL : 9223372036854775807ULL;
    for (; p < s.size(); ++p) {
        if (s[p] < '0' || s[p] > '9') return false;
        unsigned d = s[p] - '0';
        if (x > (limit - d) / 10) return false;
        x = x * 10 + d;
    }
    if (neg && x == 0) return false;
    value = neg ? (x == 9223372036854775808ULL ? LLONG_MIN : -(long long)x) : (long long)x;
    return true;
}

int main(int argc, char **argv) {
    if (argc < 3) { puts("POINTS 0"); return 0; }
    Reader in(argv[1]), out(argv[2]);
    long long n, m, k;
    if (!integer(in, n) || !integer(in, m) || !integer(out, k) || k < 0 || k > n * m) {
        puts("POINTS 0"); return 0;
    }
    vector<vector<int>> columns(n + 1);
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (!integer(out, r) || !integer(out, c) || r < 1 || r > n || c < 1 || c > m) {
            puts("POINTS 0"); return 0;
        }
        auto &v = columns[r];
        if (find(v.begin(), v.end(), (int)c) != v.end()) { puts("POINTS 0"); return 0; }
        v.push_back((int)c);
    }
    string extra;
    if (out.token(extra)) { puts("POINTS 0"); return 0; }
    unordered_map<long long, int> seen;
    seen.reserve(min<long long>(k * k / 2 + 1, 2000000));
    for (long long r = 1; r <= n; ++r) {
        auto &v = columns[r];
        for (size_t i = 0; i < v.size(); ++i) for (size_t j = 0; j < i; ++j) {
            long long a = min(v[i], v[j]), b = max(v[i], v[j]);
            long long key = (a << 32) | b;
            if (++seen[key] > 1) { puts("POINTS 0"); return 0; }
        }
    }
    double U = floor(min({(double)n * sqrt((double)m) + m, (double)m * sqrt((double)n) + n, (double)n * m}));
    double low = 100 * min(1.0, max(0.0, (double)k / (1.5 * U)));
    double points = low <= 60 ? low : min(100.0, 60 + log((double)k / (0.9 * U)));
    printf("POINTS %.10f\n", points);
}
