// Checker for problem 213 (Sequence Shift): sort permutation by cyclic shifts of fixed-length windows.
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXBYTES = 32u << 20;  // a valid output is < 5 MB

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
    // returns false if no token / not an integer / overflow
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
        if (q < s.size() && !isspace((unsigned char)s[q])) return false;  // e.g. "12abc" or "1.5"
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

int main(int argc, char** argv) {
    if (argc < 3) fin(0, "usage");
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) fin(0, "bad input");
    vector<int> a(n);
    for (auto& x : a) in >> x;

    string out;
    bool big;
    if (!readFile(argv[2], out, big)) fin(0, "cannot open output");
    if (big) fin(0, "output too large");
    Tok t(out);
    long long x, m;
    if (!t.nextInt(x)) fin(0, "no x");
    if (!t.nextInt(m)) fin(0, "no m");
    if (x < 1 || x > n) fin(0, "x out of range");
    if (m < 0 || m > 230LL * n) fin(0, "m out of range");
    vector<int> cur = a;
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!t.nextInt(l) || !t.nextInt(r) || !t.nextInt(d)) fin(0, "truncated ops");
        if (l < 1 || r > n || l > r || r - l + 1 != x) fin(0, "bad interval");
        if (d != 0 && d != 1) fin(0, "bad direction");
        if (x >= 2) {
            if (d == 0) rotate(cur.begin() + (l - 1), cur.begin() + l, cur.begin() + r);
            else rotate(cur.begin() + (l - 1), cur.begin() + (r - 1), cur.begin() + r);
        }
    }
    if (!t.atEnd()) fin(0, "trailing tokens");
    for (int i = 0; i < n; i++)
        if (cur[i] != i + 1) fin(0, "not sorted");
    double T = (double)m, N = n, P;
    if (m == 0) P = 100;
    else {
        double Plow = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
        if (Plow <= 60.0) P = Plow;
        else P = min(100.0, 60.0 + log(23.0 * N / T));
    }
    fprintf(stderr, "m=%lld\n", m);
    printf("POINTS %.6f\n", P);
    return 0;
}
