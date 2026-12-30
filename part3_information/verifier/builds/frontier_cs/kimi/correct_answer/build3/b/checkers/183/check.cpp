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
    int n, m, R;
    if (!(input >> n >> m) || !(reference >> R) || R <= 0) return finish(0);
    vector<pair<int,int>> edges(m);
    for (auto &e : edges) if (!(input >> e.first >> e.second)) return finish(0);
    vector<unsigned char> chosen(n + 1);
    long long count = 0;
    for (int i = 1; i <= n; ++i) {
        int value;
        if (!(output >> value) || (value != 0 && value != 1)) return finish(0);
        chosen[i] = value;
        count += value;
    }
    string extra;
    if (output >> extra) return finish(0);
    for (auto [u, v] : edges) if (chosen[u] && chosen[v]) return finish(0);
    double low = 60.0 * count / R;
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(double(count) / R));
    return finish(points);
}
