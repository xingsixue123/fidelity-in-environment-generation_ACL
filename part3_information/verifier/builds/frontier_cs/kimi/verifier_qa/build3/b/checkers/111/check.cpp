#include "../common.hpp"
#include <cstdint>

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    long long n;
    if (!(input >> n)) return 0;
    std::ifstream reference(referencePath);
    long long target;
    if (!(reference >> target) || target <= 0) return 0;
    Tokens output(outputPath);
    long long m;
    if (!output.integerIn(m, 0, n)) return 0;
    int bits = 0;
    while ((1LL << bits) <= n) ++bits;
    std::size_t xorCount = 1ULL << bits;
    if (m > 0 && static_cast<unsigned long long>(m) * (m - 1) / 2 >= xorCount) return 0;
    std::vector<long long> values(m);
    std::vector<unsigned char> present(n + 1, 0);
    for (long long i = 0; i < m; ++i) {
        if (!output.integerIn(values[i], 1, n) || present[values[i]]) return 0;
        present[values[i]] = 1;
    }
    if (!output.done()) return 0;
    std::vector<unsigned char> seen(xorCount, 0);
    for (long long i = 0; i < m; ++i) {
        for (long long j = 0; j < i; ++j) {
            std::size_t value = static_cast<std::size_t>(values[i] ^ values[j]);
            if (seen[value]) return 0;
            seen[value] = 1;
        }
    }
    double low = 60.0 * m / target;
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(static_cast<double>(m) / target));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
