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
    if (argc < 3) return finish(0);
    ifstream input(argv[1]), output(argv[2]);
    int n;
    long long x;
    if (!(input >> n >> x) || n < 1 || x < 0) return finish(0);
    vector<long long> a(n);
    for (auto &v : a) if (!(input >> v)) return finish(0);
    long long claimed;
    if (!(output >> claimed) || claimed < 0 || claimed > n) return finish(0);
    vector<long long> delta(n + 1, 0);
    for (int op = 0; op < 10; ++op) {
        long long l, r, d;
        if (!(output >> l >> r >> d) || l < 1 || l > r || r > n || d < -x || d > x) return finish(0);
        delta[l - 1] += d;
        delta[r] -= d;
    }
    string extra;
    if (output >> extra) return finish(0);
    long long add = 0;
    vector<long long> tails;
    tails.reserve(n);
    for (int i = 0; i < n; ++i) {
        add += delta[i];
        long long value = a[i] + add;
        auto at = lower_bound(tails.begin(), tails.end(), value);
        if (at == tails.end()) tails.push_back(value);
        else *at = value;
    }
    if (claimed != (long long)tails.size()) return finish(0);
    double low = 100.0 * claimed / n;
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(claimed / (0.6 * n)));
    return finish(points);
}
