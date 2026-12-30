#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 64'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    if (!in) { pts(0); return 0; }

    int n;
    if (!(in >> n) || n < 1) { pts(0); return 0; }
    vector<int> a(n);
    for (int i = 0; i < n; ++i) if (!(in >> a[i])) { pts(0); return 0; }

    int x;
    long long m;
    if (!(out >> x >> m)) { pts(0); return 0; }
    if (x < 1 || x > n || m < 0 || m > 230LL * n) { pts(0); return 0; }

    vector<int> cur = a;
    for (long long z = 0; z < m; ++z) {
        int l, r, d;
        if (!(out >> l >> r >> d)) { pts(0); return 0; }
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1)) {
            pts(0); return 0;
        }
        --l; --r;
        if (d == 0) {
            int t = cur[l];
            for (int i = l; i < r; ++i) cur[i] = cur[i + 1];
            cur[r] = t;
        } else {
            int t = cur[r];
            for (int i = r; i > l; --i) cur[i] = cur[i - 1];
            cur[l] = t;
        }
    }
    {
        string extra;
        if (out >> extra) { pts(0); return 0; }
    }
    for (int i = 0; i < n; ++i) if (cur[i] != i + 1) { pts(0); return 0; }

    long double P;
    if (m == 0) {
        P = 100;
    } else {
        long double low = 60.0L * max((long double)0,
                                     ((long double)230 * n - m) / ((long double)207 * n));
        if (low <= 60.0L) {
            P = low;
        } else {
            long double r = ((long double)23 * n) / (long double)m;
            P = min((long double)100, 60.0L + logl(r));
        }
    }
    pts(P);
    return 0;
}
