// Checker for problem 15 (cut & swap prefix/suffix of a permutation).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long n;
    if (!in.integer(n) || n < 3 || n > 100000) gradererr("bad input n");
    vector<int> p(n);
    for (auto& v : p) { long long t; if (!in.integer(t)) gradererr("bad input perm"); v = (int)t; }

    // target = lexicographically smallest permutation reachable with at most 4n operations
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    if (n <= 8) {
        // exact BFS (identity is assumed reachable for larger n)
        map<vector<int>, int> dist;
        deque<vector<int>> dq;
        dist[p] = 0; dq.push_back(p);
        vector<int> best = p;
        while (!dq.empty()) {
            auto cur = dq.front(); dq.pop_front();
            int d = dist[cur];
            if (cur < best) best = cur;
            if (d >= 4 * n) continue;
            for (int x = 1; x < n; x++)
                for (int y = 1; x + y < n; y++) {
                    vector<int> nx;
                    nx.insert(nx.end(), cur.end() - y, cur.end());
                    nx.insert(nx.end(), cur.begin() + x, cur.end() - y);
                    nx.insert(nx.end(), cur.begin(), cur.begin() + x);
                    if (!dist.count(nx)) { dist[nx] = d + 1; dq.push_back(nx); }
                }
        }
        target = best;
    }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    long long m;
    if (!out.integer(m)) finish(0, "invalid: cannot read m");
    if (m < 0 || m > 4 * n) finish(0, "invalid: m out of range [0,4n]");
    vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!out.integer(x) || !out.integer(y)) finish(0, "invalid: operation truncated or malformed");
        if (x <= 0 || y <= 0 || x + y >= n) finish(0, "invalid: operation violates x>0,y>0,x+y<n");
        // [prefix x | middle | suffix y] -> [suffix | middle | prefix]
        int mid = (int)(n - x - y);
        copy(cur.end() - y, cur.end(), tmp.begin());
        copy(cur.begin() + x, cur.begin() + x + mid, tmp.begin() + y);
        copy(cur.begin(), cur.begin() + x, tmp.begin() + y + mid);
        cur.swap(tmp);
    }
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the answer (or output too large)");
    if (cur != target) finish(0, "invalid: final permutation is not the lexicographically smallest reachable one");
    double N = (double)n, x = (double)m;
    double a = 2.0 * N + 1.0;
    double L = 60.0 * max(0.0, (4.0 * N - x) / (2.0 * N - 1.0));
    double P;
    if (m == 0) P = 100.0;
    else if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(a / x));
    printf("n=%lld m=%lld\n", n, m);
    finish(P, "");
}
