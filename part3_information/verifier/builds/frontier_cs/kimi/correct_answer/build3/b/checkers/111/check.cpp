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
    long long n;
    int R;
    if (!(input >> n) || n < 1 || n > 10000000 || !(reference >> R) || R <= 0) return finish(0);
    long long m;
    if (!(output >> m) || m < (long long)sqrt(n / 2.0) || m > n) return finish(0);
    int bits = 64 - __builtin_clzll(n);
    uint64_t xor_values = 1ULL << bits;
    if (m > 1 && (uint64_t)m * (m - 1) / 2 > xor_values - 1) return finish(0);
    vector<int> values(m);
    for (long long i = 0; i < m; ++i)
        if (!(output >> values[i]) || values[i] < 1 || values[i] > n) return finish(0);
    string extra;
    if (output >> extra) return finish(0);
    sort(values.begin(), values.end());
    if (adjacent_find(values.begin(), values.end()) != values.end()) return finish(0);
    vector<uint32_t> seen(xor_values, 0);
    for (long long i = 0; i < m; ++i) for (long long j = i + 1; j < m; ++j) {
        uint32_t value = values[i] ^ values[j];
        if (seen[value]) return finish(0);
        seen[value] = 1;
    }
    double low = 60.0 * m / R;
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(double(m) / R));
    return finish(points);
}
