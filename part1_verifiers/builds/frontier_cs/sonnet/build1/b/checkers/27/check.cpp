// Checker for problem 27: no-axis-parallel-rectangle point sets in an n x m grid.
// usage: check <input> <output> <ref(unused)>
#include <bits/stdc++.h>
using namespace std;

static bool readAll(const char* path, size_t cap, string& s) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    s.clear();
    char tmp[1 << 16];
    size_t r;
    while ((r = fread(tmp, 1, sizeof tmp, f)) > 0) {
        s.append(tmp, r);
        if (s.size() > cap) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s; size_t p = 0;
    explicit Tok(const string& s_) : s(s_) {}
    // returns false at EOF; sets bad if token is not an integer
    bool next(long long& v, bool& bad) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p;
        bool neg = false;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        size_t d0 = q;
        long long x = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            if (q - d0 > 17) { bad = true; return true; }
            x = x * 10 + (s[q] - '0'); q++;
        }
        if (q == d0 || (q < s.size() && !isspace((unsigned char)s[q]))) { bad = true; return true; }
        v = neg ? -x : x; p = q; return true;
    }
    bool atEnd() { while (p < s.size() && isspace((unsigned char)s[p])) p++; return p >= s.size(); }
};
static void fail(const char* why) {
    printf("invalid: %s\nPOINTS 0\n", why);
    exit(0);
}
static long long isqrtll(long long v) {
    long long r = (long long)sqrtl((long double)v);
    while (r * r > v) r--;
    while ((r + 1) * (r + 1) <= v) r++;
    return r;
}
int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out;
    if (!readAll(argv[1], 1 << 20, in)) fail("cannot read input");
    long long n, m;
    {
        Tok t(in); bool bad = false;
        if (!t.next(n, bad) || bad || !t.next(m, bad) || bad) fail("bad input");
    }
    if (!readAll(argv[2], 64u << 20, out)) fail("output unreadable or too large");
    Tok t(out);
    long long k; bool bad = false;
    if (!t.next(k, bad) || bad) fail("missing/invalid k");
    if (k < 0 || k > n * m) fail("k out of range");
    vector<int> rr(k), cc(k);
    vector<char> seen(n * m, 0);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!t.next(r, bad) || bad) fail("bad row token");
        if (!t.next(c, bad) || bad) fail("bad col token");
        if (r < 1 || r > n || c < 1 || c > m) fail("coordinate out of range");
        long long id = (r - 1) * m + (c - 1);
        if (seen[id]) fail("duplicate point");
        seen[id] = 1;
        rr[i] = (int)(r - 1); cc[i] = (int)(c - 1);
    }
    if (!t.atEnd()) fail("extra tokens after the k points");
    // rectangle check; orient so that the "pair" dimension is the smaller one
    bool swapAxes = (m > n);          // lines = columns, items = rows when m>n
    long long lines = swapAxes ? m : n, items = swapAxes ? n : m;
    vector<vector<int>> L(lines);
    for (long long i = 0; i < k; i++) {
        if (swapAxes) L[cc[i]].push_back(rr[i]); else L[rr[i]].push_back(cc[i]);
    }
    vector<char> pairSeen((size_t)(items * (items - 1) / 2 + 1), 0);
    for (long long l = 0; l < lines; l++) {
        auto& v = L[l];
        sort(v.begin(), v.end());
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                long long x = v[a], y = v[b];       // x<y
                long long id = y * (y - 1) / 2 + x;
                if (pairSeen[id]) fail("axis-parallel rectangle found");
                pairSeen[id] = 1;
            }
    }
    // scoring
    long long U1 = isqrtll(n * n * m) + m;   // floor(n*sqrt(m)+m)
    long long U2 = isqrtll(m * m * n) + n;   // floor(m*sqrt(n)+n)
    long long U = min(min(U1, U2), n * m);
    double P;
    if (U <= 0) P = 0;
    else if (10 * k <= 9 * U) {               // x <= 0.9U  <=> L(x)<=60
        P = 100.0 * min(1.0, (double)k / (1.5 * U));
    } else {
        P = min(100.0, 60.0 + log((double)k / (0.9 * (double)U)));
    }
    if (P < 0) P = 0;
    printf("valid k=%lld U=%lld\nPOINTS %.9f\n", k, U, P);
    return 0;
}
