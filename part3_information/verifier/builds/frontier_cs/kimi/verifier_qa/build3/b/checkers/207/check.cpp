#include "../common.hpp"

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    int n;
    if (!(input >> n)) return 0;
    std::vector<int> values(n);
    for (int &value : values) input >> value;
    int planned;
    if (!(input >> planned)) return 0;
    std::vector<std::pair<int, int>> swaps(planned);
    for (auto &swap : swaps) input >> swap.first >> swap.second;
    std::ifstream reference(referencePath);
    double baseline, target;
    if (!(reference >> baseline >> target)) return 0;

    Tokens output(outputPath);
    long long rounds;
    if (!output.integerIn(rounds, 0, planned)) return 0;
    long long sum = 0;
    for (long long round = 0; round < rounds; ++round) {
        std::swap(values[swaps[round].first], values[swaps[round].second]);
        long long u, v;
        if (!output.integerIn(u, 0, n - 1) || !output.integerIn(v, 0, n - 1)) return 0;
        std::swap(values[u], values[v]);
        sum += std::llabs(u - v);
    }
    long long claimed;
    if (!output.integer(claimed) || !output.done()) return 0;
    long long actual = rounds * sum;
    if (claimed != actual) return 0;
    for (int i = 0; i < n; ++i) if (values[i] != i) return 0;
    if (actual == 0) return 100;
    double low = 60.0 * std::max(0.0, (baseline - actual) / (baseline - target));
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(target / actual));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
