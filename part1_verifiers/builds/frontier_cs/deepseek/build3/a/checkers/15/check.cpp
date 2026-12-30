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
    if (n < 3 || n > 1000 || (long long)in.size() < 1 + n) { cout << "POINTS 0\n"; return 0; }
    vector<int> p(n);
    for (int i = 0; i < n; ++i) {
        if (in[1+i] < 1 || in[1+i] > n) { cout << "POINTS 0\n"; return 0; }
        p[i] = (int)in[1+i];
    }
    // target
    vector<int> target(n);
    for (int i = 0; i < n; ++i) target[i] = i+1;
    if (n == 3) {
        vector<int> rev = {p[2], p[1], p[0]};
        target = min(p, rev);
    }
    ifstream out(argv[2]);
    long long m;
    if (!(out >> m)) { cout << "POINTS 0\n"; return 0; }
    if (m < 0 || m > 4LL*n) { cout << "POINTS 0\n"; return 0; }
    vector<int> cur = p;
    for (long long k = 0; k < m; ++k) {
        long long x, y;
        if (!(out >> x >> y)) { cout << "POINTS 0\n"; return 0; }
        if (x <= 0 || y <= 0 || x + y >= n) { cout << "POINTS 0\n"; return 0; }
        int X = (int)x, Y = (int)y;
        vector<int> nxt;
        nxt.reserve(n);
        for (int i = n-Y; i < n; ++i) nxt.push_back(cur[i]);
        for (int i = X; i < n-Y; ++i) nxt.push_back(cur[i]);
        for (int i = 0; i < X; ++i) nxt.push_back(cur[i]);
        cur.swap(nxt);
    }
    if (cur != target) { cout << "POINTS 0\n"; return 0; }

    double P;
    if (m == 0) {
        P = 100.0;
    } else {
        double B = 2.0*n - 1.0;
        double L = 60.0 * max(0.0, (4.0*n - (double)m) / B);
        if (L <= 60.0) P = L;
        else {
            double a = 2.0*n + 1.0;
            double r = a / (double)m;
            P = min(100.0, 60.0 + log(r));
        }
    }
    if (!isfinite(P)) P = 0;
    P = max(0.0, min(100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10);
    cout << "POINTS " << P << "\n";
    return 0;
}
