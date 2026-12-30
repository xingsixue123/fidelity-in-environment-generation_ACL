#include "../common.hpp"

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    int n;
    if (!(input >> n)) return 0;
    std::ifstream reference(referencePath);
    long long target;
    if (!(reference >> target) || target <= 0) return 0;
    Tokens output(outputPath);
    std::vector<int> value(n + 1);
    long long prefix = 0, maximum = 0;
    for (int i = 1; i <= n; ++i) {
        long long current;
        if (!output.integer(current) || (current != -1 && current != 1)) return 0;
        value[i] = static_cast<int>(current);
        prefix += current;
        maximum = std::max(maximum, std::llabs(prefix));
    }
    if (!output.done() || value[1] != 1) return 0;
    std::vector<int> smallest(n + 1, 0);
    for (int i = 2; i <= n; ++i) {
        if (smallest[i] == 0) {
            smallest[i] = i;
            if (static_cast<long long>(i) * i <= n) {
                for (long long j = static_cast<long long>(i) * i; j <= n; j += i) {
                    if (smallest[j] == 0) smallest[j] = i;
                }
            }
        }
        int prime = smallest[i];
        if (value[i] != value[prime] * value[i / prime]) return 0;
    }
    double low = 60.0 * target / maximum;
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(static_cast<double>(target) / maximum));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
