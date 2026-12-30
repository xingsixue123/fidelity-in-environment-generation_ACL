#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 4) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    ifstream fref(argv[3]);
    if (!fin || !fout || !fref) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 5000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);
    int n;
    if (!(fin >> n) || n < 2 || n > 1000) { cout << "POINTS 0\n"; return 0; }
    long double R;
    if (!(fref >> R) || !isfinite(R) || R <= 0) { cout << "POINTS 0\n"; return 0; }

    long double claimed;
    if (!(fout >> claimed) || !isfinite(claimed) || claimed < 0) { cout << "POINTS 0\n"; return 0; }
    vector<array<long double,3>> p(n);
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < 3; ++j) {
            if (!(fout >> p[i][j]) || !isfinite(p[i][j])) { cout << "POINTS 0\n"; return 0; }
        }
    }
    string extra;
    if (fout >> extra) { cout << "POINTS 0\n"; return 0; }

    const long double NORM_TOL = 2e-9L;
    for (int i = 0; i < n; ++i) {
        long double norm2 = p[i][0] * p[i][0] + p[i][1] * p[i][1] + p[i][2] * p[i][2];
        if (norm2 > 1.0L + NORM_TOL) { cout << "POINTS 0\n"; return 0; }
    }
    long double actual = numeric_limits<long double>::infinity();
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            long double dx = p[i][0] - p[j][0];
            long double dy = p[i][1] - p[j][1];
            long double dz = p[i][2] - p[j][2];
            long double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < 0) d2 = 0;
            actual = min(actual, sqrtl(d2));
        }
    }
    long double diff = fabsl(claimed - actual);
    long double scale = max(1.0L, max(fabsl(claimed), fabsl(actual)));
    if (diff > 1e-6L * scale) { cout << "POINTS 0\n"; return 0; }

    long double X = claimed;
    long double ans;
    if (X == 0.0L) ans = 0.0L;
    else {
        long double L = 60.0L * X / R;
        if (L <= 60.0L) ans = max(0.0L, min(100.0L, L));
        else {
            long double r = X / R;
            ans = max(0.0L, min(100.0L, 60.0L + logl(r)));
        }
    }
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)ans << "\n";
    return 0;
}
