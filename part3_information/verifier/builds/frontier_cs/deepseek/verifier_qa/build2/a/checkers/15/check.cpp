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
    if (!in.nextInt(n) || n < 3 || n > 1000) { printf("POINTS 0\n"); return 0; }
    vector<int> p(n);
    vector<char> seen(n + 1, 0);
    for (long long i = 0; i < n; ++i) {
        long long v;
        if (!in.nextInt(v) || v < 1 || v > n || seen[v]) { printf("POINTS 0\n"); return 0; }
        seen[v] = 1; p[i] = (int)v;
    }

    vector<int> target = p;
    if (n == 3) {
        vector<int> sw = {p[2], p[1], p[0]};
        if (sw < target) target = sw;
    } else {
        for (int i = 0; i < n; ++i) target[i] = i + 1;
    }

    long long m;
    if (!out.nextInt(m) || m < 0 || m > 4 * n) { printf("POINTS 0\n"); return 0; }
    vector<int> cur = p;
    for (long long op = 0; op < m; ++op) {
        long long x, y;
        if (!out.nextInt(x) || !out.nextInt(y)) { printf("POINTS 0\n"); return 0; }
        if (x <= 0 || y <= 0 || x + y >= n) { printf("POINTS 0\n"); return 0; }
        int X = (int)x, Y = (int)y;
        vector<int> nxt; nxt.reserve(n);
        for (int i = n - Y; i < n; ++i) nxt.push_back(cur[i]);
        for (int i = X; i < n - Y; ++i) nxt.push_back(cur[i]);
        for (int i = 0; i < X; ++i) nxt.push_back(cur[i]);
        cur.swap(nxt);
    }
    if (!out.allWhitespace()) { printf("POINTS 0\n"); return 0; }
    if (cur != target) { printf("POINTS 0\n"); return 0; }

    double a = 2.0 * n + 1.0;
    double L = 60.0 * max(0.0, (4.0 * n - (double)m) / (2.0 * n - 1.0));
    double P;
    if (m == 0) P = 100.0;
    else if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(a / (double)m));
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
