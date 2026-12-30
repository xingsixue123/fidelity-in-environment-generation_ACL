#include <bits/stdc++.h>
using namespace std;

static int finish(double points) {
    if (!isfinite(points)) points = 0;
    points = max(0.0, min(100.0, points));
    cout << "POINTS " << setprecision(12) << points << '\n';
    return 0;
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) return finish(0);
    ifstream input(argv[1]), output(argv[2]);
    long long n, m;
    if (!(input >> n >> m) || n <= 0 || m <= 0 || n * m > 100000) return finish(0);

    long long k;
    if (!(output >> k) || k < 0 || k > n * m) return finish(0);
    vector<vector<int>> columns(m + 1);
    vector<unsigned char> used(n * m, 0);
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (!(output >> r >> c) || r < 1 || r > n || c < 1 || c > m) return finish(0);
        size_t at = (r - 1) * m + (c - 1);
        if (used[at]) return finish(0);
        used[at] = 1;
        columns[c].push_back((int)r);
    }
    string extra;
    if (output >> extra) return finish(0);

    const int threshold = 128;
    vector<int> high;
    size_t pair_count = 0;
    for (int c = 1; c <= m; ++c) {
        auto &rows = columns[c];
        sort(rows.begin(), rows.end());
        if ((int)rows.size() > threshold) high.push_back(c);
        else pair_count += rows.size() * (rows.size() - 1) / 2;
    }

    vector<int> row_mark(n + 1, 0);
    for (int stamp = 1; stamp <= (int)high.size(); ++stamp) {
        int hc = high[stamp - 1];
        for (int r : columns[hc]) row_mark[r] = stamp;
        for (int c = 1; c <= m; ++c) {
            if (c == hc) continue;
            bool found = false;
            for (int r : columns[c]) if (row_mark[r] == stamp) {
                if (found) return finish(0);
                found = true;
            }
        }
    }

    vector<uint64_t> row_pairs;
    row_pairs.reserve(pair_count);
    for (int c = 1; c <= m; ++c) {
        const auto &rows = columns[c];
        if ((int)rows.size() > threshold) continue;
        for (size_t i = 0; i < rows.size(); ++i)
            for (size_t j = i + 1; j < rows.size(); ++j)
                row_pairs.push_back((uint64_t(uint32_t(rows[i])) << 32) | uint32_t(rows[j]));
    }
    sort(row_pairs.begin(), row_pairs.end());
    if (adjacent_find(row_pairs.begin(), row_pairs.end()) != row_pairs.end()) return finish(0);

    long double nn = n, mm = m;
    long double bound = min(min(nn * sqrt(mm) + mm, mm * sqrt(nn) + nn), nn * mm);
    long double U = floor(bound + 1e-12L);
    long double low = 100.0L * min((long double)1.0, max((long double)0.0, k / (1.5L * U)));
    double points;
    if (low <= 60.0L) points = (double)low;
    else points = (double)min((long double)100.0, 60.0L + log(k / (0.9L * U)));
    return finish(points);
}
