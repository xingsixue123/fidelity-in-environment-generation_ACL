#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 5000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);
    int n;
    if (!(fin >> n) || n < 3 || n > 1000) { cout << "POINTS 0\n"; return 0; }
    vector<int> p(n), initial(n);
    for (int i = 0; i < n; ++i) if (!(fin >> p[i])) { cout << "POINTS 0\n"; return 0; }
    initial = p;

    long long m;
    if (!(fout >> m) || m < 0 || m > 4LL * n) { cout << "POINTS 0\n"; return 0; }
    for (long long t = 0; t < m; ++t) {
        int x, y;
        if (!(fout >> x >> y)) { cout << "POINTS 0\n"; return 0; }
        if (x <= 0 || y <= 0 || x + y >= n) { cout << "POINTS 0\n"; return 0; }
        vector<int> z;
        z.reserve(n);
        z.insert(z.end(), p.begin() + (n - y), p.end());
        z.insert(z.end(), p.begin() + x, p.end() - y);
        z.insert(z.end(), p.begin(), p.begin() + x);
        p.swap(z);
    }

    vector<int> target(n);
    if (n == 3) {
        vector<int> rev = initial;
        reverse(rev.begin(), rev.end());
        target = min(initial, rev);
    } else {
        for (int i = 0; i < n; ++i) target[i] = i + 1;
    }
    if (p != target) { cout << "POINTS 0\n"; return 0; }
    string extra;
    if (fout >> extra) { cout << "POINTS 0\n"; return 0; }

    double ans;
    if (m == 0) ans = 100.0;
    else {
        double L = 60.0 * max(0.0, ((double)4.0 * n - (double)m) / (2.0 * n - 1.0));
        if (L <= 60.0) ans = max(0.0, min(100.0, L));
        else {
            double r = (2.0 * n + 1.0) / (double)m;
            ans = max(0.0, min(100.0, 60.0 + log(r)));
        }
    }
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << ans << "\n";
    return 0;
}
