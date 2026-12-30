#include <bits/stdc++.h>
using namespace std;

static string slurp(const char* path, bool &truncated) {
    truncated = false;
    FILE* f = fopen(path, "rb");
    if (!f) return string();
    const size_t CAP = 64ull << 20;
    string s; s.reserve(1 << 20);
    char buf[1 << 16];
    size_t total = 0;
    while (total < CAP) {
        size_t want = min(sizeof(buf), CAP - total);
        size_t n = fread(buf, 1, want, f);
        if (n == 0) break;
        s.append(buf, n); total += n;
    }
    if (total == CAP) {
        char c;
        if (fread(&c, 1, 1, f) == 1) truncated = true;
    }
    fclose(f);
    return s;
}

struct Tok {
    const string &s; size_t i = 0;
    Tok(const string &str) : s(str) {}
    bool next(string &out) {
        while (i < s.size() && isspace((unsigned char)s[i])) ++i;
        if (i >= s.size()) return false;
        size_t j = i;
        while (j < s.size() && !isspace((unsigned char)s[j])) ++j;
        out.assign(s, i, j - i);
        i = j;
        return true;
    }
};

static bool parseInt(const string &t, long long &v) {
    if (t.empty()) return false;
    errno = 0; char* e = nullptr;
    long long x = strtoll(t.c_str(), &e, 10);
    if (errno || e != t.c_str() + t.size()) return false;
    v = x; return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n, m;
    if (!(in >> n >> m)) { printf("POINTS 0\n"); return 0; }
    bool trunc = false;
    string data = slurp(argv[2], trunc);
    if (trunc) { printf("POINTS 0\n"); return 0; }
    Tok tk(data);

    string t;
    long long k;
    if (!tk.next(t) || !parseInt(t, k)) { printf("POINTS 0\n"); return 0; }
    if (k < 0 || k > n * m) { printf("POINTS 0\n"); return 0; }

    vector<pair<long long,long long>> pts;
    pts.reserve((size_t)min<long long>(k, 200000));
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (!tk.next(t) || !parseInt(t, r)) { printf("POINTS 0\n"); return 0; }
        if (!tk.next(t) || !parseInt(t, c)) { printf("POINTS 0\n"); return 0; }
        if (r < 1 || r > n || c < 1 || c > m) { printf("POINTS 0\n"); return 0; }
        pts.push_back({r, c});
    }
    // No extra tokens allowed.
    if (tk.next(t)) { printf("POINTS 0\n"); return 0; }

    // distinct points
    {
        auto v = pts;
        sort(v.begin(), v.end());
        for (size_t i = 1; i < v.size(); ++i)
            if (v[i] == v[i-1]) { printf("POINTS 0\n"); return 0; }
    }

    // Check rectangle-free.  Transpose so the number of row-groups is <= 316.
    bool trans = (n > m);
    long long R = trans ? m : n;
    long long C = trans ? n : m;
    vector<vector<long long>> rows((size_t)R);
    for (auto &p : pts) {
        long long r = trans ? p.second - 1 : p.first - 1;
        long long c = trans ? p.first - 1 : p.second - 1;
        rows[r].push_back(c);
    }
    for (auto &v : rows) sort(v.begin(), v.end());
    for (long long i = 0; i < R; ++i) {
        if (rows[i].size() < 2) continue;
        for (long long j = i + 1; j < R; ++j) {
            if (rows[j].size() < 2) continue;
            const auto &a = rows[i], &b = rows[j];
            size_t x = 0, y = 0; int common = 0;
            while (x < a.size() && y < b.size()) {
                if (a[x] == b[y]) { if (++common >= 2) { printf("POINTS 0\n"); return 0; } ++x; ++y; }
                else if (a[x] < b[y]) ++x;
                else ++y;
            }
        }
    }

    long double N = (long double)n, M = (long double)m;
    long double U1 = N * sqrtl(M) + M;
    long double U2 = M * sqrtl(N) + N;
    long double U3 = N * M;
    long double U = floorl(min({U1, U2, U3}));
    if (U <= 0) { printf("POINTS 0\n"); return 0; }
    long double x = (long double)k;
    long double a = 0.9L * U;
    long double P = 0;
    if (x <= 0) P = 0;
    else {
        long double L = 100.0L * min((long double)1.0, max((long double)0.0, x / (1.5L * U)));
        if (L <= 60.0L) P = L;
        else {
            long double r = x / a;
            P = 60.0L + logl(r);
        }
    }
    P = min((long double)100.0, max((long double)0.0, P));
    printf("POINTS %.10Lf\n", P);
    return 0;
}
