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
    int n, R;
    if (!(input >> n) || n != 1000000 || !(reference >> R) || R <= 0) return finish(0);
    vector<int> f(n + 1), spf(n + 1);
    iota(spf.begin(), spf.end(), 0);
    for (int i = 2; 1LL * i * i <= n; ++i) if (spf[i] == i)
        for (int j = i * i; j <= n; j += i) if (spf[j] == j) spf[j] = i;
    long long sum = 0, best = 0;
    for (int i = 1; i <= n; ++i) {
        if (!(output >> f[i]) || (f[i] != -1 && f[i] != 1)) return finish(0);
        if (i == 1 && f[i] != 1) return finish(0);
        if (i > 1 && spf[i] != i && f[i] != f[spf[i]] * f[i / spf[i]]) return finish(0);
        sum += f[i];
        best = max(best, llabs(sum));
    }
    string extra;
    if (output >> extra || best <= 0) return finish(0);
    double low = 60.0 * R / best;
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(double(R) / best));
    return finish(points);
}
