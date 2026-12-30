#include "../common.hpp"

#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    if (!(input >> n)) return checker::reject("input");
    std::vector<int> permutation(n);
    for (int& x : permutation) input >> x;
    int m;
    if (!(input >> m)) return checker::reject("input");
    std::vector<std::pair<int, int>> planned(m);
    for (auto& swap : planned) input >> swap.first >> swap.second;
    Tokens output(argv[2]);
    long long rounds;
    if (!output.integer(rounds) || rounds < 0 || rounds > m) return checker::reject("rounds");
    std::vector<std::pair<int, int>> answers;
    answers.reserve(static_cast<std::size_t>(rounds));
    long long distance = 0;
    for (long long k = 0; k < rounds; ++k) {
        int u, v;
        if (!output.integer(u) || !output.integer(v) || u < 0 || u >= n || v < 0 || v >= n)
            return checker::reject("swap");
        answers.push_back({u, v});
        distance += std::abs(u - v);
    }
    long long claimed;
    if (!output.integer(claimed)) return checker::reject("efficiency");
    if (!output.done()) return checker::reject("trailing content");
    if (claimed != rounds * distance) return checker::reject("efficiency mismatch");
    for (long long k = 0; k < rounds; ++k) {
        std::swap(permutation[planned[k].first], permutation[planned[k].second]);
        std::swap(permutation[answers[k].first], permutation[answers[k].second]);
    }
    for (int i = 0; i < n; ++i) {
        if (permutation[i] != i) return checker::reject("not sorted");
    }
    long double value = claimed;
    if (value == 0) return checker::award(100);
    constexpr long double baseline = 3.3e15L;
    constexpr long double target = 1e13L;
    long double lower = 60 * std::max(0.0L, (baseline - value) / (baseline - target));
    return checker::award(checker::logarithmicScore(value, target, lower, false));
}
