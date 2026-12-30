#include "../checker_common.h"

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    int n;
    long long x;
    if (!input.integer(n) || !input.integer(x) || n < 1 || x < 0)
        return checker::result(0, "bad input");
    vector<long long> temperatures(n);
    for (auto &value : temperatures) if (!input.integer(value)) return checker::result(0, "bad input");
    long long claimed;
    if (!output.integer(claimed)) return checker::result(0, "missing LIS length");
    for (int operation = 0; operation < 10; ++operation) {
        long long left, right, delta;
        if (!output.integer(left) || !output.integer(right) || !output.integer(delta) ||
            left < 1 || right < left || right > n || delta < -x || delta > x)
            return checker::result(0, "bad operation");
        for (long long i = left - 1; i < right; ++i) temperatures[i] += delta;
    }
    if (!output.done()) return checker::result(0, "extra output");
    vector<long long> tails;
    for (long long value : temperatures) {
        auto it = lower_bound(tails.begin(), tails.end(), value);
        if (it == tails.end()) tails.push_back(value);
        else *it = value;
    }
    long long length = tails.size();
    if (claimed != length) return checker::result(0, "incorrect claimed LIS");
    double low = 100.0 * length / n;
    return checker::result(checker::logarithmic_score(low, length / (0.6 * n)));
}
