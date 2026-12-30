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
    int n, m;
    long long B, H;
    if (!(input >> n) || n < 1 || !(reference >> B >> H) || H < 0 || B <= H) return finish(0);
    vector<int> a(n);
    for (auto &v : a) if (!(input >> v)) return finish(0);
    if (!(input >> m) || m < 1) return finish(0);
    vector<pair<int,int>> jerry(m);
    for (auto &e : jerry) if (!(input >> e.first >> e.second)) return finish(0);
    long long rounds;
    if (!(output >> rounds) || rounds < 0 || rounds > m) return finish(0);
    long long distance_sum = 0;
    for (long long k = 0; k < rounds; ++k) {
        long long u, v;
        if (!(output >> u >> v) || u < 0 || u >= n || v < 0 || v >= n) return finish(0);
        auto [x, y] = jerry[k];
        swap(a[x], a[y]);
        swap(a[u], a[v]);
        distance_sum += llabs(u - v);
    }
    long long claimed;
    if (!(output >> claimed) || claimed < 0) return finish(0);
    string extra;
    if (output >> extra) return finish(0);
    for (int i = 0; i < n; ++i) if (a[i] != i) return finish(0);
    if (rounds != 0 && distance_sum > LLONG_MAX / rounds) return finish(0);
    long long value = rounds * distance_sum;
    if (claimed != value) return finish(0);
    if (value == 0) return finish(100);
    if (H == 0) return finish(0);
    double low = 60.0 * max(0.0, double(B - value) / double(B - H));
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(double(H) / value));
    return finish(points);
}
