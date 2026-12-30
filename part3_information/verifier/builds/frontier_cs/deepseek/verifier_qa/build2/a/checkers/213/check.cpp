#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f; int c; bool bad = false;
    Scanner(FILE* f_) : f(f_), c(-2) {}
    int get() { if (c == -2) c = fgetc(f); int r = c; c = fgetc(f); return r; }
    bool nextInt(long long &v) {
        int ch; do { ch = get(); } while (ch != EOF && isspace(ch));
        if (ch == EOF) return false;
        int sgn = 1;
        if (ch == '-') { sgn = -1; ch = get(); }
        else if (ch == '+') ch = get();
        if (ch < '0' || ch > '9') return false;
        long long x = 0;
        int digits = 0;
        while (ch >= '0' && ch <= '9') {
            if (++digits > 18) return false;
            x = x * 10 + (ch - '0'); ch = get();
        }
        if (ch != EOF && !isspace(ch)) bad = true;
        v = sgn * x; return true;
    }
    bool allWhitespace() {
        if (bad) return false;
        while (c != EOF) { if (!isspace(c)) return false; c = fgetc(f); }
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb"); FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    Scanner in(fi), out(fo);
    long long n;
    if (!in.nextInt(n) || n < 1 || n > 1000) { printf("POINTS 0\n"); return 0; }
    vector<int> a(n + 1);
    vector<char> seen(n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v;
        if (!in.nextInt(v) || v < 1 || v > n || seen[v]) { printf("POINTS 0\n"); return 0; }
        seen[v] = 1; a[i] = (int)v;
    }

    long long x, m;
    if (!out.nextInt(x) || !out.nextInt(m)) { printf("POINTS 0\n"); return 0; }
    if (x < 1 || x > n || m < 0 || m > 230 * n) { printf("POINTS 0\n"); return 0; }
    long long limitOps = m;
    for (long long op = 0; op < limitOps; ++op) {
        long long l, r, d;
        if (!out.nextInt(l) || !out.nextInt(r) || !out.nextInt(d)) { printf("POINTS 0\n"); return 0; }
        if (l < 1 || r < l || r > n || r - l + 1 != x || (d != 0 && d != 1)) { printf("POINTS 0\n"); return 0; }
        int L = (int)l, R = (int)r;
        if (d == 0) {
            int tmp = a[L];
            for (int i = L; i < R; ++i) a[i] = a[i + 1];
            a[R] = tmp;
        } else {
            int tmp = a[R];
            for (int i = R; i > L; --i) a[i] = a[i - 1];
            a[L] = tmp;
        }
    }
    if (!out.allWhitespace()) { printf("POINTS 0\n"); return 0; }
    for (long long i = 1; i <= n; ++i) if (a[i] != i) { printf("POINTS 0\n"); return 0; }

    double P;
    if (m == 0) P = 100.0;
    else {
        double ref = 23.0 * n;
        double L = 60.0 * max(0.0, (230.0 * n - (double)m) / (207.0 * n));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(ref / (double)m));
    }
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
