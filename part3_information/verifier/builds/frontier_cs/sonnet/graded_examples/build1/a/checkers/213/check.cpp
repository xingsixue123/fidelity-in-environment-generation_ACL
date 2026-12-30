// Checker for problem 213 (Sequence Shift).  usage: check <input> <output> <reference>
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

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    string in = slurp(argv[1], 1 << 22);
    Tok ti(in);
    string t;
    long long n;
    ti.next(t);
    toInt(t, n);
    vector<int> a(n);
    for (int i = 0; i < n; i++) {
        ti.next(t);
        long long v;
        toInt(t, v);
        a[i] = (int)v;
    }
    string out = slurp(argv[2], (size_t)16 << 20);
    Tok to(out);
    long long x, m;
    if (!to.next(t) || !toInt(t, x)) finish(0, "bad x");
    if (!to.next(t) || !toInt(t, m)) finish(0, "bad m");
    if (x < 1 || x > n) finish(0, "x out of range");
    if (m < 0 || m > 230 * n) finish(0, "m out of range");
    for (long long k = 0; k < m; k++) {
        string t1, t2, t3;
        long long l, r, d;
        if (!to.next(t1) || !to.next(t2) || !to.next(t3)) finish(0, "missing operation");
        if (!toInt(t1, l) || !toInt(t2, r) || !toInt(t3, d)) finish(0, "bad operation");
        if (l < 1 || r > n || l > r || r - l + 1 != x) finish(0, "bad interval");
        if (d != 0 && d != 1) finish(0, "bad direction");
        int* b = a.data() + (l - 1);
        if (x > 1) {
            if (d == 0) std::rotate(b, b + 1, b + x);       // left shift: first element goes to the end
            else std::rotate(b, b + x - 1, b + x);         // right shift: last element goes to the front
        }
    }
    if (to.next(t)) finish(0, "trailing tokens");
    for (int i = 0; i < n; i++)
        if (a[i] != i + 1) finish(0, "not sorted");
    double T = (double)m, N = (double)n, P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (230 * N - T) / (207 * N));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(23 * N / T));
    }
    fprintf(stderr, "n=%lld x=%lld m=%lld\n", n, x, m);
    finish(P, "ok");
}
