#include <bits/stdc++.h>
using namespace std;

static double points_for(long long n, long long t) {
    if (t == 0) return 100.0;
    double low = 60.0 * max(0.0, (230.0 * n - (double)t) / (207.0 * n));
    if (low <= 60.0) return max(0.0, low);
    double a = 23.0 * n;
    return min(100.0, 60.0 + log(a / (double)t));
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]), out(argv[2]);
    long long n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }
    vector<int> p(n);
    for (int i = 0; i < n; ++i) if (!(in >> p[i])) { cout << "POINTS 0\n"; return 0; }
    long long x, m;
    if (!(out >> x >> m)) { cout << "POINTS 0\n"; return 0; }
    if (x < 1 || x > n || m < 0 || m > 230LL * n) { cout << "POINTS 0\n"; return 0; }
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    for (long long z = 0; z < m; ++z) {
        long long l, r, d;
        if (!(out >> l >> r >> d)) { cout << "POINTS 0\n"; return 0; }
        if (!(1 <= l && l <= r && r <= n && r - l + 1 == x && (d == 0 || d == 1))) {
            cout << "POINTS 0\n"; return 0;
        }
        int L = (int)l - 1, R = (int)r - 1;
        if (d == 0) rotate(p.begin() + L, p.begin() + L + 1, p.begin() + R + 1);
        else rotate(p.begin() + L, p.begin() + R, p.begin() + R + 1);
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    if (p != target) { cout << "POINTS 0\n"; return 0; }
    cout << fixed << setprecision(10) << "POINTS " << points_for(n, m) << "\n";
    return 0;
}
