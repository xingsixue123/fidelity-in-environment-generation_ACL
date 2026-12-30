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
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 16'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    if (!in) { pts(0); return 0; }

    int n;
    if (!(in >> n) || n < 1) { pts(0); return 0; }
    vector<int> a(n);
    for (int i = 0; i < n; ++i) if (!(in >> a[i])) { pts(0); return 0; }

    long long m;
    if (!(out >> m) || m < 0 || m > 4LL * n) { pts(0); return 0; }
    vector<int> cur = a;
    for (long long z = 0; z < m; ++z) {
        int x, y;
        if (!(out >> x >> y)) { pts(0); return 0; }
        if (x <= 0 || y <= 0 || (long long)x + y >= n) { pts(0); return 0; }
        vector<int> nxt;
        nxt.reserve(n);
        for (int i = n - y; i < n; ++i) nxt.push_back(cur[i]);
        for (int i = x; i < n - y; ++i) nxt.push_back(cur[i]);
        for (int i = 0; i < x; ++i) nxt.push_back(cur[i]);
        cur.swap(nxt);
    }
    {
        string extra;
        if (out >> extra) { pts(0); return 0; }
    }
    vector<int> target(n);
    if (n == 3) {
        vector<int> rev = a;
        reverse(rev.begin(), rev.end());
        target = min(a, rev);
    } else {
        iota(target.begin(), target.end(), 1);
    }
    for (int i = 0; i < n; ++i) {
        if (cur[i] != target[i]) { pts(0); return 0; }
    }

    long double P;
    if (m == 0) {
        P = 100;
    } else {
        long double L = 60.0L * max((long double)0,
                                   ((long double)4 * n - m) / ((long double)2 * n - 1));
        if (L <= 60.0L) {
            P = L;
        } else {
            long double r = ((long double)2 * n + 1) / (long double)m;
            P = min((long double)100, 60.0L + logl(r));
        }
    }
    pts(P);
    return 0;
}
