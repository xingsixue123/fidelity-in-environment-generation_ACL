#include "../checker_common.h"
#include <unordered_set>

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    long long n, m;
    if (!input.integer(n) || !input.integer(m) || n < 1 || m < 1 || n * m > 100000)
        return checker::result(0, "bad input");
    long long k;
    if (!output.integer(k) || k < 0 || k > n * m) return checker::result(0, "bad point count");

    bool transpose = n > m;
    long long rows = transpose ? m : n, cols = transpose ? n : m;
    vector<vector<int>> by_row(rows);
    unordered_set<long long> seen;
    seen.reserve(static_cast<size_t>(k) * 2 + 1);
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (!output.integer(r) || !output.integer(c) || r < 1 || r > n || c < 1 || c > m)
            return checker::result(0, "bad coordinate");
        if (transpose) swap(r, c);
        long long key = (r - 1) * cols + c - 1;
        if (!seen.insert(key).second) return checker::result(0, "duplicate point");
        by_row[r - 1].push_back(static_cast<int>(c));
    }
    if (!output.done()) return checker::result(0, "extra output");
    for (auto &row : by_row) sort(row.begin(), row.end());
    for (long long first = 0; first < rows; ++first) {
        for (long long second = first + 1; second < rows; ++second) {
            size_t i = 0, j = 0;
            int common = 0;
            while (i < by_row[first].size() && j < by_row[second].size()) {
                if (by_row[first][i] < by_row[second][j]) ++i;
                else if (by_row[first][i] > by_row[second][j]) ++j;
                else {
                    if (++common == 2) return checker::result(0, "rectangle");
                    ++i; ++j;
                }
            }
        }
    }
    double dn = n, dm = m;
    double upper = min({dn * sqrt(dm) + dm, dm * sqrt(dn) + dn, dn * dm});
    double physical = floor(upper);
    double low = 100.0 * min(1.0, max(0.0, static_cast<double>(k) / (1.5 * physical)));
    double score = low <= 60.0 ? low : min(100.0, 60.0 + log(static_cast<double>(k) / (0.9 * physical)));
    return checker::result(score);
}
