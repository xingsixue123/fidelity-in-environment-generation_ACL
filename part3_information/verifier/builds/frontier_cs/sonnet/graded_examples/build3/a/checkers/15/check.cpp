// Checker for problem 15: make the permutation lexicographically smallest reachable with <= 4n
// "swap prefix and suffix" operations, then score by number of operations.
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXBYTES = 32u << 20;

static bool readFile(const char* path, string& s, bool& tooBig) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    tooBig = false;
    if (fseek(f, 0, SEEK_END) == 0) {
        long sz = ftell(f);
        if (sz >= 0) {
            if ((unsigned long)sz > MAXBYTES) { tooBig = true; fclose(f); return true; }
            s.resize((size_t)sz);
            rewind(f);
            size_t got = sz ? fread(&s[0], 1, (size_t)sz, f) : 0;
            s.resize(got);
            fclose(f);
            return true;
        }
        rewind(f);
    }
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + n > MAXBYTES) { tooBig = true; break; }
        s.append(buf, n);
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s;
    size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    bool nextInt(long long& v) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        bool neg = false;
        size_t q = p;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        if (q >= s.size() || !isdigit((unsigned char)s[q])) return false;
        long long x = 0;
        int digs = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            x = x * 10 + (s[q] - '0');
            if (++digs > 15) return false;
            q++;
        }
        if (q < s.size() && !isspace((unsigned char)s[q])) return false;
        p = q;
        v = neg ? -x : x;
        return true;
    }
    bool atEnd() {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        return p >= s.size();
    }
};
static void fin(double pts, const char* why) {
    fprintf(stderr, "%s\n", why);
    printf("POINTS %.6f\n", pts);
    exit(0);
}

static vector<int> applyOp(const vector<int>& p, int x, int y) {
    int n = p.size();
    vector<int> q;
    q.reserve(n);
    q.insert(q.end(), p.begin() + (n - y), p.end());
    q.insert(q.end(), p.begin() + x, p.begin() + (n - y));
    q.insert(q.end(), p.begin(), p.begin() + x);
    return q;
}

// Lexicographically smallest permutation reachable within 4n operations (exact BFS, small n only).
static vector<int> bestReachableSmall(const vector<int>& p) {
    int n = p.size();
    map<vector<int>, int> dist;
    deque<vector<int>> dq;
    dist[p] = 0;
    dq.push_back(p);
    vector<int> best = p;
    while (!dq.empty()) {
        auto cur = dq.front();
        dq.pop_front();
        int d = dist[cur];
        if (cur < best) best = cur;
        if (d == 4 * n) continue;
        for (int x = 1; x < n; x++)
            for (int y = 1; x + y < n; y++) {
                auto nx = applyOp(cur, x, y);
                if (!dist.count(nx)) { dist[nx] = d + 1; dq.push_back(nx); }
            }
    }
    return best;
}

int main(int argc, char** argv) {
    if (argc < 3) fin(0, "usage");
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) fin(0, "bad input");
    vector<int> p(n);
    for (auto& x : p) in >> x;

    // target: lexicographically smallest permutation reachable. For n >= 9 we assume it is the identity
    // (always reachable within 4n ops for larger n); exact BFS for tiny n.
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    if (n <= 8) target = bestReachableSmall(p);

    string out;
    bool big;
    if (!readFile(argv[2], out, big)) fin(0, "cannot open output");
    if (big) fin(0, "output too large");
    Tok t(out);
    long long m;
    if (!t.nextInt(m)) fin(0, "no m");
    if (m < 0 || m > 4LL * n) fin(0, "m out of range");
    vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!t.nextInt(x) || !t.nextInt(y)) fin(0, "truncated ops");
        if (x <= 0 || y <= 0 || x + y >= n) fin(0, "bad (x,y)");
        // new = suffix(y) + middle + prefix(x)
        int X = (int)x, Y = (int)y;
        copy(cur.begin() + (n - Y), cur.end(), tmp.begin());
        copy(cur.begin() + X, cur.begin() + (n - Y), tmp.begin() + Y);
        copy(cur.begin(), cur.begin() + X, tmp.begin() + (n - X));
        cur.swap(tmp);
    }
    if (!t.atEnd()) fin(0, "trailing tokens");
    if (cur != target) fin(0, "final permutation is not the lexicographically smallest reachable");
    double x = (double)m, N = n, P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4.0 * N - x) / (2.0 * N - 1.0));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log((2.0 * N + 1.0) / x));
    }
    fprintf(stderr, "m=%lld\n", m);
    printf("POINTS %.6f\n", P);
    return 0;
}
