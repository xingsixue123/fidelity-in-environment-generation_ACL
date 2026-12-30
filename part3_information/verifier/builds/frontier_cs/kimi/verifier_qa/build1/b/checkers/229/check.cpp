#include "../common.hpp"

#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    long long limit;
    if (!(input >> n >> limit)) return checker::reject("input");
    std::vector<long long> temperature(n);
    for (long long& x : temperature) input >> x;
    Tokens output(argv[2]);
    long long claimed;
    if (!output.integer(claimed)) return checker::reject("claim");
    std::vector<long long> difference(n + 1, 0);
    for (int operation = 0; operation < 10; ++operation) {
        int left, right;
        long long delta;
        if (!output.integer(left) || !output.integer(right) || !output.integer(delta) ||
            left < 1 || right > n || left > right || delta < -limit || delta > limit)
            return checker::reject("operation");
        difference[left - 1] += delta;
        difference[right] -= delta;
    }
    if (!output.done()) return checker::reject("trailing content");
    long long addition = 0;
    std::vector<long long> tails;
    tails.reserve(n);
    for (int i = 0; i < n; ++i) {
        addition += difference[i];
        long long value = temperature[i] + addition;
        auto it = std::lower_bound(tails.begin(), tails.end(), value);
        if (it == tails.end()) tails.push_back(value);
        else *it = value;
    }
    long long length = static_cast<long long>(tails.size());
    if (claimed != length) return checker::reject("LIS mismatch");
    long double lower = 100.0L * length / n;
    long double reference = 0.6L * n;
    return checker::award(checker::logarithmicScore(length, reference, lower, true));
}
