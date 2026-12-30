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

static inline uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb"); FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    Scanner in(fi), out(fo);
    long long n, q;
    if (!in.nextInt(n) || !in.nextInt(q) || n < 1 || n > 4096 || q < 1 || q > 65536) { printf("POINTS 0\n"); return 0; }
    vector<int> a(n + 1);
    vector<char> seen(n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        long long v;
        if (!in.nextInt(v) || v < 1 || v > n || seen[v]) { printf("POINTS 0\n"); return 0; }
        seen[v] = 1; a[i] = (int)v;
    }
    vector<int> ql(q), qr(q);
    for (long long i = 0; i < q; ++i) {
        long long l, r;
        if (!in.nextInt(l) || !in.nextInt(r) || l < 1 || r < l || r > n) { printf("POINTS 0\n"); return 0; }
        ql[i] = (int)l; qr[i] = (int)r;
    }

    vector<uint64_t> rnd1(n + 1), rnd2(n + 1), pref1(n + 1), pref2(n + 1);
    for (int v = 1; v <= n; ++v) {
        rnd1[v] = splitmix64((uint64_t)v * 0x9e3779b97f4a7c15ULL + 123456789ULL);
        rnd2[v] = splitmix64((uint64_t)v * 0xc2b2ae3d27d4eb4fULL + 987654321ULL);
    }
    for (int i = 1; i <= n; ++i) {
        pref1[i] = pref1[i - 1] + rnd1[a[i]];
        pref2[i] = pref2[i - 1] + rnd2[a[i]];
    }

    long long cntE;
    if (!out.nextInt(cntE) || cntE < n || cntE > 2200000LL) { printf("POINTS 0\n"); return 0; }
    vector<int> mn((size_t)cntE + 1), mx((size_t)cntE + 1), sz((size_t)cntE + 1);
    vector<uint64_t> h1((size_t)cntE + 1), h2((size_t)cntE + 1);
    for (int i = 1; i <= n; ++i) {
        int v = a[i];
        mn[i] = mx[i] = v; sz[i] = 1;
        h1[i] = rnd1[v]; h2[i] = rnd2[v];
    }
    long long ops = cntE - n;
    long long cur = n;
    for (long long op = 0; op < ops; ++op) {
        long long u, v;
        if (!out.nextInt(u) || !out.nextInt(v)) { printf("POINTS 0\n"); return 0; }
        if (u < 1 || v < 1 || u > cur || v > cur) { printf("POINTS 0\n"); return 0; }
        if (mx[(size_t)u] >= mn[(size_t)v]) { printf("POINTS 0\n"); return 0; }
        int ni = (int)(cur + 1);
        mn[ni] = mn[(size_t)u];
        mx[ni] = mx[(size_t)v];
        sz[ni] = sz[(size_t)u] + sz[(size_t)v];
        if (sz[ni] > n) { printf("POINTS 0\n"); return 0; }
        h1[ni] = h1[(size_t)u] + h1[(size_t)v];
        h2[ni] = h2[(size_t)u] + h2[(size_t)v];
        ++cur;
    }
    for (long long i = 0; i < q; ++i) {
        long long k;
        if (!out.nextInt(k) || k < 1 || k > cntE) { printf("POINTS 0\n"); return 0; }
        int l = ql[i], r = qr[i];
        uint64_t th1 = pref1[r] - pref1[l - 1];
        uint64_t th2 = pref2[r] - pref2[l - 1];
        int tsz = r - l + 1;
        int id = (int)k;
        if (sz[id] != tsz || h1[id] != th1 || h2[id] != th2) { printf("POINTS 0\n"); return 0; }
    }
    if (!out.allWhitespace()) { printf("POINTS 0\n"); return 0; }

    double P;
    if (cntE == 0) P = 100.0;
    else {
        double L = 100.0 * (1.0 - (double)cntE / 2200000.0);
        if (L <= 60.0) P = max(0.0, L);
        else P = min(100.0, 60.0 + log(880000.0 / (double)cntE));
    }
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
