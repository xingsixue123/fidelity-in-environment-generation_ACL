#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        long long n, m;
        if (!(input >> n >> m) || n < 1 || m < 1 || n * m > 100000) throw 0;
        ifstream output(argv[2]);
        string token;
        auto next_integer = [&](long long &value) {
            if (!(output >> token) || token.size() > 100) return false;
            char *end = nullptr;
            errno = 0;
            value = strtoll(token.c_str(), &end, 10);
            return errno != ERANGE && end != token.c_str() && *end == 0;
        };
        long long k;
        if (!next_integer(k) || k < 0 || k > n * m) throw 0;
        vector<vector<int>> columns(n);
        unordered_set<long long> seen;
        seen.reserve(k * 2 + 1);
        for (long long i = 0; i < k; ++i) {
            long long row, column;
            if (!next_integer(row) || !next_integer(column) || row < 1 || row > n || column < 1 || column > m) throw 0;
            --row; --column;
            long long code = row * m + column;
            if (!seen.insert(code).second) throw 0;
            columns[row].push_back(column);
        }
        if (output >> token) throw 0;
        vector<int> active_rows;
        for (int row = 0; row < n; ++row) {
            sort(columns[row].begin(), columns[row].end());
            if (columns[row].size() >= 2) active_rows.push_back(row);
        }
        for (int position = 0; position < (int)active_rows.size(); ++position) {
            int row = active_rows[position];
            for (int previous_position = 0; previous_position < position; ++previous_position) {
                int previous = active_rows[previous_position];
                const auto &a = columns[previous];
                const auto &b = columns[row];
                size_t i = 0, j = 0;
                int common = 0;
                while (i < a.size() && j < b.size()) {
                    if (a[i] == b[j]) { ++common; ++i; ++j; }
                    else if (a[i] < b[j]) ++i;
                    else ++j;
                }
                if (common >= 2) throw 0;
            }
        }
        long double bound = min((long double)n * m,
            min(n * sqrt((long double)m) + m, m * sqrt((long double)n) + n));
        long long upper = floor(bound);
        double low = 100.0 * min(1.0, max(0.0, (double)k / (1.5 * upper)));
        points = low <= 60 ? low : min(100.0, 60.0 + log((double)k / (0.9 * upper)));
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
