#include <bits/stdc++.h>
using namespace std;

static int finish(double points) {
    if (!isfinite(points)) points = 0;
    cout << "POINTS " << setprecision(12) << max(0.0, min(100.0, points)) << '\n';
    return 0;
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 4) return finish(0);
    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n, mstd;
    if (!(input >> n) || !(reference >> mstd)) return finish(0);
    vector<long long> a(n), b(n);
    for (auto &v : a) if (!(input >> v)) return finish(0);
    for (auto &v : b) if (!(input >> v)) return finish(0);
    string verdict, extra;
    if (!(output >> verdict)) return finish(0);
    if (mstd < 0) return finish(verdict == "No" && !(output >> extra) ? 100 : 0);
    if (verdict != "Yes") return finish(0);
    long long m;
    if (!(output >> m) || m < 0) return finish(0);
    if ((mstd == 0 && m > 0) || (mstd > 0 && m > 2LL * mstd)) return finish(0);
    for (long long k = 0; k < m; ++k) {
        long long i, j;
        if (!(output >> i >> j) || i < 1 || i >= j || j > n) return finish(0);
        --i; --j;
        long long old_i = a[i], old_j = a[j];
        a[i] = old_j - 1;
        a[j] = old_i + 1;
    }
    if (a != b || (output >> extra)) return finish(0);
    if (m == 0) return finish(100);
    if (mstd == 0) return finish(0);
    double low = 60.0 * max(0.0, (2.0 * mstd - m) / mstd);
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(double(mstd) / m));
    return finish(points);
}
