#include "../common.hpp"

using checker::Tokens;

double run(const char *inputPath, const char *outputPath, const char *referencePath) {
    std::ifstream input(inputPath);
    int n;
    if (!(input >> n)) return 0;
    std::vector<long long> a(n), b(n);
    long long sumA = 0, sumB = 0;
    for (long long &value : a) { input >> value; sumA += value; }
    for (long long &value : b) { input >> value; sumB += value; }
    bool possible = sumA == sumB;
    if (n == 2 && possible) {
        possible = a == b || (a[0] == b[1] - 1 && a[1] == b[0] + 1);
    }
    std::ifstream reference(referencePath);
    long long standard;
    if (!(reference >> standard)) return 0;
    if ((standard < 0) == possible) return 0;

    Tokens output(outputPath);
    std::string answer;
    if (!output.next(answer)) return 0;
    std::transform(answer.begin(), answer.end(), answer.begin(), [](unsigned char c) { return std::tolower(c); });
    if (answer == "no") return output.done() && !possible ? 100.0 : 0.0;
    if (answer != "yes" || !possible) return 0;
    long long count;
    if (!output.integerIn(count, 0, std::numeric_limits<int>::max())) return 0;
    for (long long step = 0; step < count; ++step) {
        long long i, j;
        if (!output.integerIn(i, 1, n - 1) || !output.integerIn(j, i + 1, n)) return 0;
        long long oldI = a[i - 1], oldJ = a[j - 1];
        a[i - 1] = oldJ - 1;
        a[j - 1] = oldI + 1;
    }
    if (!output.done() || a != b) return 0;
    if (count == 0) return 100;
    if (standard == 0) return 0;
    double low = 60.0 * std::max(0.0, (2.0 * standard - count) / standard);
    if (low <= 60.0) return low;
    return std::min(100.0, 60.0 + std::log(static_cast<double>(standard) / count));
}

int main(int argc, char **argv) { return checker::entry(argc, argv, run); }
