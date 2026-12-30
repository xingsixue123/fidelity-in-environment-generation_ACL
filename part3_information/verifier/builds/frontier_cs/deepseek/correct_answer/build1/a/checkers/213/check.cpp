#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int n;
    if (!(in >> n)) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n);
    for (int i = 0; i < n; i++) if (!(in >> a[i])) { cout << "POINTS 0\n"; return 0; }
    vector<int> sorted = a;
    sort(sorted.begin(), sorted.end());
    for (int i = 0; i < n; i++) if (sorted[i] != i + 1) { cout << "POINTS 0\n"; return 0; }

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 50000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    long long x, m;
    if (!(out >> x >> m)) { cout << "POINTS 0\n"; return 0; }
    if (x < 1 || x > n) { cout << "POINTS 0\n"; return 0; }
    if (m < 0 || m > 230LL * n) { cout << "POINTS 0\n"; return 0; }
    vector<int> cur = a;
    for (long long k = 0; k < m; k++) {
        long long l, r, d;
        if (!(out >> l >> r >> d)) { cout << "POINTS 0\n"; return 0; }
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1)) {
            cout << "POINTS 0\n"; return 0;
        }
        int L = (int)l - 1, R = (int)r;
        if (d == 0) {
            // left shift by one
            rotate(cur.begin() + L, cur.begin() + L + 1, cur.begin() + R);
        } else {
            rotate(cur.begin() + L, cur.begin() + R - 1, cur.begin() + R);
        }
    }
    if (cur != sorted) { cout << "POINTS 0\n"; return 0; }

    double T = (double)m;
    double P;
    if (m == 0) P = 100.0;
    else {
        double Plow = 60.0 * max(0.0, (230.0 * n - T) / (207.0 * n));
        if (Plow <= 60.0) P = Plow;
        else {
            double r = (23.0 * n) / T;
            P = min(100.0, 60.0 + log(r));
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
