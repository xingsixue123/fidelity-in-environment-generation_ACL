#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 10000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);
    int n;
    if (!(fin >> n) || n < 1 || n > 1000) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n);
    for (int i = 0; i < n; ++i) if (!(fin >> a[i])) { cout << "POINTS 0\n"; return 0; }

    int x;
    long long m;
    if (!(fout >> x >> m) || x < 1 || x > n || m < 0 || m > 230LL * n) {
        cout << "POINTS 0\n"; return 0;
    }
    for (long long i = 0; i < m; ++i) {
        int l, r, d;
        if (!(fout >> l >> r >> d)) { cout << "POINTS 0\n"; return 0; }
        if (l < 1 || r > n || l > r || r - l + 1 != x || (d != 0 && d != 1)) {
            cout << "POINTS 0\n"; return 0;
        }
        if (d == 0) rotate(a.begin() + (l - 1), a.begin() + l, a.begin() + r);
        else rotate(a.begin() + (l - 1), a.begin() + (r - 1), a.begin() + r);
    }
    for (int i = 0; i < n; ++i) if (a[i] != i + 1) { cout << "POINTS 0\n"; return 0; }
    string extra;
    if (fout >> extra) { cout << "POINTS 0\n"; return 0; }

    long double ans;
    long long T = m;
    if (T == 0) ans = 100.0L;
    else {
        long double p_low = 60.0L * max(0.0L, (230.0L * n - (long double)T) / (207.0L * n));
        if (p_low <= 60.0L) ans = max(0.0L, min(100.0L, p_low));
        else {
            long double r = 23.0L * n / (long double)T;
            ans = max(0.0L, min(100.0L, 60.0L + logl(r)));
        }
    }
    ans = max(0.0L, min(100.0L, ans));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)ans << "\n";
    return 0;
}
