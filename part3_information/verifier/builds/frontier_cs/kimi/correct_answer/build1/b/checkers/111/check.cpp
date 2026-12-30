#include "../checker_common.h"
#include <cstdint>

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    long long n, m;
    if (!input.integer(n) || n < 1 || n > 10000000) return checker::result(0, "bad input");
    if (!output.integer(m) || m < 0 || m > n) return checker::result(0, "bad set size");
    long long required = static_cast<long long>(sqrt(static_cast<double>(n / 2)));
    while ((required + 1) * (required + 1) <= n / 2) ++required;
    while (required * required > n / 2) --required;
    if (m < required) return checker::result(0, "set too small");
    vector<int> values(m);
    for (long long i = 0; i < m; ++i) {
        if (!output.integer(values[i]) || values[i] < 1 || values[i] > n)
            return checker::result(0, "bad element");
    }
    if (!output.done()) return checker::result(0, "extra output");
    sort(values.begin(), values.end());
    if (adjacent_find(values.begin(), values.end()) != values.end())
        return checker::result(0, "duplicate element");
    int bits = 1;
    while ((1LL << bits) <= n) ++bits;
    unsigned long long pairs = static_cast<unsigned long long>(m) * (m - 1) / 2;
    if (pairs > (1ULL << bits)) return checker::result(0, "too many pairs");
    vector<uint32_t> xors;
    xors.reserve(pairs);
    for (size_t i = 0; i < values.size(); ++i)
        for (size_t j = i + 1; j < values.size(); ++j)
            xors.push_back(static_cast<uint32_t>(values[i] ^ values[j]));
    sort(xors.begin(), xors.end());
    if (adjacent_find(xors.begin(), xors.end()) != xors.end())
        return checker::result(0, "duplicate XOR");
    Input reference(argv[3]);
    long long target;
    if (!reference.integer(target) || target <= 0) return checker::result(0, "bad reference");
    double low = 60.0 * m / target;
    return checker::result(checker::logarithmic_score(low, static_cast<double>(m) / target));
}
