// Checker for problem 15 (prefix/suffix swap, lexicographically smallest permutation).
// usage: check <input> <contestant output> <reference (unused)>
// Output: m, then m pairs "x y". Whitespace is free; extra non-whitespace output => invalid.
// Valid iff every operation is legal, m <= 4n and the final permutation is the lexicographically
// smallest permutation reachable with at most 4n operations. For n >= 10 that is the identity
// (sorting is always possible, see DECISIONS.md); for n <= 9 it is computed exactly by BFS.
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    printf("%s\n", msg.c_str());
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}

struct Tok {
    string buf; size_t p = 0;
    bool load(const char* fn, size_t cap) {
        FILE* f = fopen(fn, "rb");
        if (!f) return false;
        if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return false; }
        long sz = ftell(f);
        if (sz < 0 || (size_t)sz > cap) { fclose(f); return false; }
        fseek(f, 0, SEEK_SET);
        buf.resize((size_t)sz);
        size_t got = sz > 0 ? fread(&buf[0], 1, (size_t)sz, f) : 0;
        fclose(f);
        buf.resize(got);
        return true;
    }
    static bool ws(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipws() { while (p < buf.size() && ws(buf[p])) p++; }
    bool atEnd() { skipws(); return p >= buf.size(); }
    bool nextInt(long long& out) {
        skipws();
        if (p >= buf.size()) return false;
        size_t q = p; bool neg = false;
        if (buf[q] == '-') { neg = true; q++; }
        if (q >= buf.size() || !isdigit((unsigned char)buf[q])) return false;
        long long v = 0; int cnt = 0;
        while (q < buf.size() && isdigit((unsigned char)buf[q])) {
            v = v * 10 + (buf[q] - '0'); q++;
            if (++cnt > 17) return false;
        }
        if (q < buf.size() && !ws(buf[q])) return false;
        p = q; out = neg ? -v : v;
        return true;
    }
};

static vector<int> applyOp(const vector<int>& p, int x, int y) {
    int n = p.size();
    vector<int> r;
    r.reserve(n);
    r.insert(r.end(), p.begin() + (n - y), p.end());
    r.insert(r.end(), p.begin() + x, p.begin() + (n - y));
    r.insert(r.end(), p.begin(), p.begin() + x);
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    Tok in, out;
    if (!in.load(argv[1], 1 << 26)) { printf("cannot read input\nPOINTS 0\n"); return 0; }
    long long n;
    if (!in.nextInt(n)) { printf("bad input\nPOINTS 0\n"); return 0; }
    vector<int> p(n);
    for (auto& v : p) { long long t; in.nextInt(t); v = (int)t; }
    if (!out.load(argv[2], 1 << 23)) finish(0, "output unreadable or too large");
    long long m;
    if (!out.nextInt(m)) finish(0, "missing/invalid m");
    if (m < 0 || m > 4 * n) finish(0, "m out of range [0,4n]");
    vector<int> cur = p;
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!out.nextInt(x) || !out.nextInt(y)) finish(0, "missing/invalid operation");
        if (x <= 0 || y <= 0 || x + y >= n) finish(0, "illegal operation (need x>0, y>0, x+y<n)");
        // in-place: [A | B | C] -> [C | B | A]
        cur = applyOp(cur, (int)x, (int)y);
    }
    if (!out.atEnd()) finish(0, "extra non-whitespace output after the complete answer");
    // target
    vector<int> target(n);
    if (n <= 9) {
        // exact BFS over everything reachable within 4n operations
        map<vector<int>, int> dist;
        dist[p] = 0;
        deque<vector<int>> q;
        q.push_back(p);
        vector<int> best = p;
        while (!q.empty()) {
            vector<int> s = q.front(); q.pop_front();
            int d = dist[s];
            if (s < best) best = s;
            if (d == 4 * n) continue;
            for (int x = 1; x < n; x++)
                for (int y = 1; x + y < n; y++) {
                    vector<int> r = applyOp(s, x, y);
                    if (!dist.count(r)) { dist[r] = d + 1; q.push_back(r); }
                }
        }
        target = best;
    } else {
        for (int i = 0; i < n; i++) target[i] = i + 1;
    }
    if (cur != target) finish(0, "final permutation is not the lexicographically smallest reachable one");
    double x = (double)m, nn = (double)n;
    double a = 2 * nn + 1;
    double P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4 * nn - x) / (2 * nn - 1));
        if (L <= 60.0) P = L; else P = min(100.0, 60.0 + log(a / x));
    }
    char buf[100]; snprintf(buf, sizeof buf, "valid, m=%lld", m);
    finish(P, buf);
}
