#include "../common.hpp"
#include <cstdint>
#include <unordered_set>
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n, m, k;
        if (!input.open() || !output.open() || !input.integer(n) || !input.integer(m)) return points(0);
        if (n < 1 || m < 1 || n * m > 100000 || !output.integer(k) || k < 0 || k > n * m) return points(0);

        std::vector<std::vector<int>> rows(n);
        std::unordered_set<long long> cells;
        cells.reserve(static_cast<size_t>(k) * 2 + 1);
        for (long long i = 0; i < k; ++i) {
            long long r, c;
            if (!output.integer(r) || !output.integer(c) || r < 1 || r > n || c < 1 || c > m) return points(0);
            long long key = (r - 1) * m + (c - 1);
            if (!cells.insert(key).second) return points(0);
            rows[r - 1].push_back(static_cast<int>(c));
        }
        if (!output.finished()) return points(0);

        std::unordered_set<uint64_t> column_pairs;
        column_pairs.reserve(static_cast<size_t>(k) * 2 + 1);
        for (const auto &row : rows) {
            for (size_t i = 0; i < row.size(); ++i) {
                for (size_t j = i + 1; j < row.size(); ++j) {
                    uint64_t a = static_cast<uint64_t>(row[i]);
                    uint64_t b = static_cast<uint64_t>(row[j]);
                    if (a > b) std::swap(a, b);
                    uint64_t key = (a << 32) | b;
                    if (!column_pairs.insert(key).second) return points(0);
                }
            }
        }

        double upper = std::floor(std::min({n * std::sqrt(static_cast<double>(m)) + m,
                                            m * std::sqrt(static_cast<double>(n)) + n,
                                            static_cast<double>(n * m)}));
        double x = static_cast<double>(k);
        double lower = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * upper)));
        double score = lower <= 60 ? lower : std::min(100.0, 60.0 + std::log(x / (0.9 * upper)));
        return points(score);
    } catch (...) {
        return points(0);
    }
}
