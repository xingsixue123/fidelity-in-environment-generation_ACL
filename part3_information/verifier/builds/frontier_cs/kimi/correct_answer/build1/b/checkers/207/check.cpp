#include "../checker_common.h"

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    int n, m;
    if (!input.integer(n) || n < 1) return checker::result(0, "bad input");
    vector<int> permutation(n);
    for (int &value : permutation) if (!input.integer(value)) return checker::result(0, "bad input");
    if (!input.integer(m) || m < 1) return checker::result(0, "bad input");
    vector<pair<int, int>> planned(m);
    for (auto &[u, v] : planned)
        if (!input.integer(u) || !input.integer(v)) return checker::result(0, "bad input");
    long long rounds;
    if (!output.integer(rounds) || rounds < 0 || rounds > m)
        return checker::result(0, "bad round count");
    long long sum = 0;
    for (long long round = 0; round < rounds; ++round) {
        int u, v;
        if (!output.integer(u) || !output.integer(v) || u < 0 || u >= n || v < 0 || v >= n)
            return checker::result(0, "bad swap");
        swap(permutation[planned[round].first], permutation[planned[round].second]);
        swap(permutation[u], permutation[v]);
        sum += abs(u - v);
    }
    long long claimed;
    if (!output.integer(claimed) || !output.done()) return checker::result(0, "bad value or extra output");
    long long value = rounds * sum;
    if (claimed != value) return checker::result(0, "incorrect claimed value");
    for (int i = 0; i < n; ++i) if (permutation[i] != i)
        return checker::result(0, "not sorted");
    if (value == 0) return checker::result(100);
    Input reference(argv[3]);
    long long baseline, target;
    if (!reference.integer(baseline) || !reference.integer(target) || target <= 0 || baseline < target)
        return checker::result(0, "bad reference");
    if (baseline == target) return checker::result(value <= target ? 60 : 0);
    double low = 60.0 * max(0.0, static_cast<double>(baseline - value) / (baseline - target));
    return checker::result(checker::logarithmic_score(low, static_cast<double>(target) / value));
}
