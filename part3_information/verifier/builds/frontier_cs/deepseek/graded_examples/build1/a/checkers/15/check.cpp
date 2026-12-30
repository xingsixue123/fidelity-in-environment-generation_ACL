#include <bits/stdc++.h>
using namespace std;

static double points_for(long long n, long long m) {
    if (m == 0) return 100.0;
    double low = 60.0 * max(0.0, (4.0 * n - (double)m) / (2.0 * n - 1.0));
    if (low <= 60.0) return max(0.0, low);
    double a = 2.0 * n + 1.0;
    return min(100.0, 60.0 + log(a / (double)m));
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    ifstream out(argv[2]);
    long long n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }
    vector<int> orig(n);
    for (int i = 0; i < n; ++i) if (!(in >> orig[i])) { cout << "POINTS 0\n"; return 0; }

    long long m;
    if (!(out >> m) || m < 0 || m > 4 * n) { cout << "POINTS 0\n"; return 0; }
    vector<pair<int,int>> ops;
    ops.reserve((size_t)m);
    for (long long i = 0; i < m; ++i) {
        long long x, y;
        if (!(out >> x >> y)) { cout << "POINTS 0\n"; return 0; }
        if (x <= 0 || y <= 0 || x + y >= n || x > n || y > n) {
            cout << "POINTS 0\n"; return 0;
        }
        ops.emplace_back((int)x, (int)y);
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }

    vector<int> p = orig;
    for (auto [x, y] : ops) {
        vector<int> q;
        q.reserve(n);
        for (int i = (int)n - y; i < n; ++i) q.push_back(p[i]);
        for (int i = x; i < n - y; ++i) q.push_back(p[i]);
        for (int i = 0; i < x; ++i) q.push_back(p[i]);
        p.swap(q);
    }

    vector<int> target(n);
    if (n >= 4) {
        iota(target.begin(), target.end(), 1);
    } else if (n == 3) {
        vector<int> rev = orig;
        reverse(rev.begin(), rev.end());
        target = min(orig, rev);
    } else {
        iota(target.begin(), target.end(), 1);
    }
    if (p != target) { cout << "POINTS 0\n"; return 0; }
    cout << fixed << setprecision(10) << "POINTS " << points_for(n, m) << "\n";
    return 0;
}
