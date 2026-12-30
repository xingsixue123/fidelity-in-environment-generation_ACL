// Checker for problem 15 (prefix/suffix block swap, lexicographically smallest permutation).
// usage: check <input> <output> <reference>   (reference unused; target is computed)
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const char* msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg, pts);
    exit(0);
}
static string slurp(const char* path, size_t cap) {
    string s;
    FILE* f = fopen(path, "rb");
    if (!f) return s;
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, n);
        if (s.size() > cap) break;
    }
    fclose(f);
    return s;
}
struct Tok {
    const string& s;
    size_t i = 0;
    explicit Tok(const string& str) : s(str) {}
    bool next(string& t) {
        while (i < s.size() && isspace((unsigned char)s[i])) i++;
        if (i >= s.size()) return false;
        size_t j = i;
        while (j < s.size() && !isspace((unsigned char)s[j])) j++;
        t = s.substr(i, j - i);
        i = j;
        return true;
    }
};
static bool toInt(const string& t, long long& v) {
    if (t.empty() || t.size() > 18) return false;
    size_t k = 0;
    if (t[0] == '-' || t[0] == '+') k = 1;
    if (k == t.size()) return false;
    for (size_t i = k; i < t.size(); i++)
        if (!isdigit((unsigned char)t[i])) return false;
    v = atoll(t.c_str());
    return true;
}

// apply operation: [P|M|S] -> [S|M|P]
static void applyOp(vector<int>& a, int x, int y) {
    int n = a.size();
    // swap blocks element-wise: prefix of length x with suffix of length y
    vector<int> r;
    r.reserve(n);
    r.insert(r.end(), a.begin() + (n - y), a.end());
    r.insert(r.end(), a.begin() + x, a.begin() + (n - y));
    r.insert(r.end(), a.begin(), a.begin() + x);
    a.swap(r);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 22);
    Tok ti(in);
    string t;
    long long n;
    ti.next(t);
    toInt(t, n);
    vector<int> p(n);
    for (int i = 0; i < n; i++) {
        ti.next(t);
        long long v;
        toInt(t, v);
        p[i] = (int)v;
    }
    // target: lexicographically smallest permutation reachable with <= 4n operations
    vector<int> target(n);
    if (n <= 8) {
        // exact BFS over all reachable permutations within 4n operations
        map<vector<int>, int> dist;
        deque<vector<int>> q;
        dist[p] = 0;
        q.push_back(p);
        vector<int> best = p;
        while (!q.empty()) {
            vector<int> cur = q.front();
            q.pop_front();
            int d = dist[cur];
            if (cur < best) best = cur;
            if (d >= 4 * n) continue;
            for (int x = 1; x < n; x++)
                for (int y = 1; x + y < n; y++) {
                    vector<int> nx = cur;
                    applyOp(nx, x, y);
                    if (!dist.count(nx)) {
                        dist[nx] = d + 1;
                        q.push_back(nx);
                    }
                }
        }
        target = best;
    } else {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }

    string out = slurp(argv[2], (size_t)4 << 20);
    Tok to(out);
    if (!to.next(t)) finish(0, "empty output");
    long long m;
    if (!toInt(t, m)) finish(0, "bad m");
    if (m < 0 || m > 4 * n) finish(0, "m out of range");
    vector<int> a = p;
    for (long long k = 0; k < m; k++) {
        long long x, y;
        string t1, t2;
        if (!to.next(t1) || !to.next(t2)) finish(0, "missing operation");
        if (!toInt(t1, x) || !toInt(t2, y)) finish(0, "bad operation");
        if (x <= 0 || y <= 0 || x + y >= n) finish(0, "illegal x,y");
        applyOp(a, (int)x, (int)y);
    }
    if (to.next(t)) finish(0, "trailing tokens");
    if (a != target) finish(0, "final permutation is not the lexicographically smallest one");
    double x = (double)m, N = (double)n;
    double P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4 * N - x) / (2 * N - 1));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log((2 * N + 1) / x));
    }
    fprintf(stderr, "n=%lld m=%lld\n", n, m);
    finish(P, "ok");
}
