#include "../checker_common.h"

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    int n;
    if (!input.integer(n) || n < 1) return checker::result(0, "bad input");
    vector<int> f(n + 1), spf(n + 1);
    for (int i = 1; i <= n; ++i) {
        if (!output.integer(f[i]) || (f[i] != -1 && f[i] != 1))
            return checker::result(0, "values must be +/-1");
    }
    if (!output.done() || f[1] != 1) return checker::result(0, "wrong length or f(1)");
    for (int i = 2; i <= n; ++i) spf[i] = i;
    for (long long p = 2; p * p <= n; ++p) if (spf[p] == p)
        for (long long j = p * p; j <= n; j += p) if (spf[j] == j) spf[j] = p;
    long long prefix = 0, maximum = 0;
    for (int i = 1; i <= n; ++i) {
        if (i > 1 && spf[i] != i && f[i] != f[spf[i]] * f[i / spf[i]])
            return checker::result(0, "not completely multiplicative");
        prefix += f[i];
        maximum = max(maximum, llabs(prefix));
    }
    Input reference(argv[3]);
    long long target;
    if (!reference.integer(target) || target <= 0) return checker::result(0, "bad reference");
    double low = 60.0 * target / maximum;
    return checker::result(checker::logarithmic_score(low, static_cast<double>(target) / maximum));
}
