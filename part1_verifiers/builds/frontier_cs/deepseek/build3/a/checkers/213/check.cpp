#include <bits/stdc++.h>
using namespace std;

static vector<long long> readInts(const string& path, size_t maxCount = SIZE_MAX) {
    ifstream in(path);
    vector<long long> v;
    long long x;
    while (v.size() < maxCount && (in >> x)) v.push_back(x);
    return v;
}

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    vector<long long> in = readInts(argv[1]);
    if (in.empty()) { cout << "POINTS 0\n"; return 0; }
    long long n = in[0];
    if (n < 1 || n > 1000 || (long long)in.size() < 1 + n) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n);
    vector<char> seen(n+1, 0);
    for (int i = 0; i < n; ++i) {
        long long v = in[1+i];
        if (v < 1 || v > n || seen[v]) { cout << "POINTS 0\n"; return 0; }
        seen[v] = 1; a[i] = (int)v;
    }
    ifstream out(argv[2]);
    long long x, m;
    if (!(out >> x >> m)) { cout << "POINTS 0\n"; return 0; }
    if (x < 1 || x > n || m < 0 || m > 230LL*n) { cout << "POINTS 0\n"; return 0; }
    for (long long k = 0; k < m; ++k) {
        long long l, r, d;
        if (!(out >> l >> r >> d)) { cout << "POINTS 0\n"; return 0; }
        if (l < 1 || r > n || l > r || r - l + 1 != x) { cout << "POINTS 0\n"; return 0; }
        if (d != 0 && d != 1) { cout << "POINTS 0\n"; return 0; }
        int L = (int)l - 1, R = (int)r - 1, X = (int)x;
        if (d == 0) {
            int tmp = a[L];
            for (int i = L; i < R; ++i) a[i] = a[i+1];
            a[R] = tmp;
        } else {
            int tmp = a[R];
            for (int i = R; i > L; --i) a[i] = a[i-1];
            a[L] = tmp;
        }
    }
    for (int i = 0; i < n; ++i) if (a[i] != i+1) { cout << "POINTS 0\n"; return 0; }

    double P;
    if (m == 0) P = 100.0;
    else {
        double p_low = 60.0 * max(0.0, (230.0*n - (double)m) / (207.0*n));
        if (p_low <= 60.0) P = p_low;
        else {
            double a_ref = 23.0*n;
            P = min(100.0, 60.0 + log(a_ref / (double)m));
        }
    }
    if (!isfinite(P)) P = 0;
    P = max(0.0, min(100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10);
    cout << "POINTS " << P << "\n";
    return 0;
}
