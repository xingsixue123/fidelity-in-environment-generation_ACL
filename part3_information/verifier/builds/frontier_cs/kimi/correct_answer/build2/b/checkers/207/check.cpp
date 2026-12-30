#include "../common.hpp"
#include <utility>
#include <vector>

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n, m;
        if (!input.open() || !output.open() || !input.integer(n) || n < 1 || n > 200000) return points(0);
        std::vector<int> permutation(n);
        for (int &value : permutation) {
            long long current;
            if (!input.integer(current) || current < 0 || current >= n) return points(0);
            value = static_cast<int>(current);
        }
        if (!input.integer(m) || m < 1 || m > 600000) return points(0);
        std::vector<std::pair<int, int>> jerry(m);
        for (auto &[u, v] : jerry) {
            long long x, y;
            if (!input.integer(x) || !input.integer(y) || x < 0 || x >= n || y < 0 || y >= n) return points(0);
            u = static_cast<int>(x);
            v = static_cast<int>(y);
        }
        long long rounds;
        if (!output.integer(rounds) || rounds < 0 || rounds > m) return points(0);
        long long distance_sum = 0;
        for (long long round = 0; round < rounds; ++round) {
            std::swap(permutation[jerry[round].first], permutation[jerry[round].second]);
            long long u, v;
            if (!output.integer(u) || !output.integer(v) || u < 0 || u >= n || v < 0 || v >= n) return points(0);
            std::swap(permutation[u], permutation[v]);
            distance_sum += std::llabs(u - v);
        }
        long long claimed;
        if (!output.integer(claimed) || !output.finished()) return points(0);
        for (long long i = 0; i < n; ++i) if (permutation[i] != i) return points(0);
        if (rounds != 0 && distance_sum > std::numeric_limits<long long>::max() / rounds) return points(0);
        long long value = rounds * distance_sum;
        if (claimed != value) return points(0);
        if (value == 0) return points(100);

        std::ifstream reference(argv[3]);
        long long baseline, target;
        if (!(reference >> baseline >> target) || target <= 0 || baseline <= target) return points(0);
        double lower = 60.0 * std::max(0.0, static_cast<double>(baseline - value) / (baseline - target));
        return points(minimize_score(value, target, lower));
    } catch (...) {
        return points(0);
    }
}
