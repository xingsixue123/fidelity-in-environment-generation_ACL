#include "../common.hpp"
#include <cstdint>

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *) {
    std::ifstream input(inputPath);
    long long n, limit;
    if (!(input >> n >> limit)) return 0;
    std::vector<long long> temperatures(n);
    for (long long &value : temperatures) input >> value;
    Tokens output(outputPath);
    long long claimed;
    if (!output.integer(claimed)) return 0;
    for (int operation = 0; operation < 10; ++operation) {
        long long left, right, delta;
        if (!output.integerIn(left, 1, n) || !output.integerIn(right, left, n) || !output.integerIn(delta, -limit, limit)) return 0;
        for (long long i = left - 1; i < right; ++i) temperatures[i] += delta;
    }
    if (!output.done()) return 0;
    std::vector<long long> tails;
    tails.reserve(n);
    for (long long value : temperatures) {
        auto position = std::lower_bound(tails.begin(), tails.end(), value);
        if (position == tails.end()) tails.push_back(value);
        else *position = value;
    }
    long long length = tails.size();
    if (claimed != length) return 0;
    double low = 100.0 * length / n;
    if (low <= 60.0) return std::max(0.0, low);
    return std::min(100.0, 60.0 + std::log(static_cast<double>(length) / (0.6 * n)));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
