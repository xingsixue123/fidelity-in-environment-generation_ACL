#include "../common.hpp"

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    int n, m;
    if (!(input >> n >> m)) return 0;
    std::vector<std::pair<int, int>> edges(m);
    for (auto &edge : edges) input >> edge.first >> edge.second;
    std::ifstream reference(referencePath);
    long long target;
    if (!(reference >> target) || target <= 0) return 0;
    Tokens output(outputPath);
    std::vector<unsigned char> selected(n + 1);
    long long count = 0;
    for (int i = 1; i <= n; ++i) {
        long long value;
        if (!output.integerIn(value, 0, 1)) return 0;
        selected[i] = value;
        count += value;
    }
    if (!output.done()) return 0;
    for (const auto &edge : edges) if (selected[edge.first] && selected[edge.second]) return 0;
    double low = 60.0 * count / target;
    if (low <= 60.0) return std::max(0.0, low);
    return std::min(100.0, 60.0 + std::log(static_cast<double>(count) / target));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
