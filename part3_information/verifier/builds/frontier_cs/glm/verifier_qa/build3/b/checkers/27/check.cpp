#include "common.hpp"
#include <algorithm>
#include <cstdint>
#include <unordered_set>

using namespace std;

int main(int argc, char** argv) {
    if (argc != 4) reject("checker arguments");
    ifstream input(argv[1]);
    ifstream output(argv[2]);
    if (!input || !output) reject("cannot open files");

    long long n, m;
    next_integer_token(input, n, "grid dimension");
    next_integer_token(input, m, "grid dimension");
    if (n < 1 || m < 1 || n > numeric_limits<int>::max() || m > numeric_limits<int>::max() || n * m > 100000) {
        reject("bad input");
    }

    long long k;
    next_integer_token(output, k, "point count");
    if (k < 0 || k > n * m) reject("bad point count");
    unordered_set<uint64_t> used;
    used.reserve(static_cast<size_t>(k) * 2 + 1);
    vector<vector<int>> rows(static_cast<size_t>(n) + 1);
    for (long long index = 0; index < k; ++index) {
        long long r, c;
        next_integer_token(output, r, "row");
        next_integer_token(output, c, "column");
        if (r < 1 || r > n || c < 1 || c > m) reject("coordinate out of range");
        uint64_t key = (static_cast<uint64_t>(r) << 32) | static_cast<uint32_t>(c);
        if (!used.insert(key).second) reject("duplicate point");
        rows[static_cast<size_t>(r)].push_back(static_cast<int>(c));
    }
    std::string extra;
    if (output >> extra) reject("trailing output");

    size_t max_row = 0;
    for (const auto& row : rows) max_row = max(max_row, row.size());
    if (max_row <= 128) {
        unordered_set<uint64_t> column_pairs;
        for (const auto& row : rows) {
            if (row.size() < 2) continue;
            for (size_t i = 0; i < row.size(); ++i) {
                for (size_t j = i + 1; j < row.size(); ++j) {
                    uint64_t a = row[i], b = row[j];
                    if (a > b) swap(a, b);
                    uint64_t key = (a << 32) | b;
                    if (!column_pairs.insert(key).second) reject("rectangle found");
                }
            }
        }
    } else {
        const size_t words = (static_cast<size_t>(m) + 63) / 64;
        vector<vector<uint64_t>> bits(rows.size(), vector<uint64_t>(words, 0));
        for (size_t r = 1; r < rows.size(); ++r) {
            for (int c : rows[r]) {
                bits[r][(static_cast<size_t>(c) - 1) / 64] |= 1ULL << ((static_cast<size_t>(c) - 1) % 64);
            }
        }
        for (size_t r1 = 1; r1 < rows.size(); ++r1) {
            if (rows[r1].empty()) continue;
            for (size_t r2 = r1 + 1; r2 < rows.size(); ++r2) {
                if (rows[r2].empty()) continue;
                int common = 0;
                for (size_t w = 0; w < words; ++w) {
                    uint64_t intersection = bits[r1][w] & bits[r2][w];
                    common += __builtin_popcountll(intersection);
                    if (common > 1) reject("rectangle found");
                }
            }
        }
    }

    long double U = min({(long double)n * sqrtl((long double)m) + m,
                         (long double)m * sqrtl((long double)n) + n,
                         (long double)n * m});
    U = floorl(U);
    long double a = 0.9L * U;
    long double low = 100.0L * min(1.0L, max(0.0L, (long double)k / (1.5L * U)));
    long double points;
    if (low <= 60.0L) {
        points = low;
    } else {
        points = min(100.0L, 60.0L + logl((long double)k / a));
    }
    cout << "POINTS " << points << '\n';
}
