// Checker for problem 213 (sequence shift sort).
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
    if (!in.integer(n) || n < 1 || n > 1000000) gradererr("bad input n");
    vector<int> a(n);
    for (auto& v : a) { long long t; if (!in.integer(t)) gradererr("bad input perm"); v = (int)t; }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    long long x, m;
    if (!out.integer(x)) finish(0, "invalid: cannot read x");
    if (!out.integer(m)) finish(0, "invalid: cannot read m");
    if (x < 1 || x > n) finish(0, "invalid: segment length x out of range [1,n]");
    if (m < 0 || m > 230 * n) finish(0, "invalid: operation count out of range [0,230n]");
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!out.integer(l) || !out.integer(r) || !out.integer(d)) finish(0, "invalid: operation truncated or malformed");
        if (l < 1 || r > n || l > r || r - l + 1 != x) finish(0, "invalid: bad segment");
        if (d != 0 && d != 1) finish(0, "invalid: bad direction");
        auto b = a.begin() + (l - 1), e = a.begin() + r;
        if (d == 0) rotate(b, b + 1, e);          // left: leftmost goes to the right end
        else rotate(b, e - 1, e);                 // right: rightmost goes to the left end
    }
    if (!out.cleanEnd()) finish(0, "invalid: extra non-whitespace output after the answer (or output too large)");
    for (long long i = 0; i < n; i++)
        if (a[i] != i + 1) finish(0, "invalid: final sequence is not sorted");
    double N = (double)n, T = (double)m;
    double ref = 23.0 * N;
    double P;
    if (m == 0) P = 100.0;
    else {
        double Plow = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
        if (Plow <= 60.0) P = Plow;
        else P = min(100.0, 60.0 + log(ref / T));
    }
    printf("n=%lld T=%lld\n", n, m);
    finish(P, "");
}
