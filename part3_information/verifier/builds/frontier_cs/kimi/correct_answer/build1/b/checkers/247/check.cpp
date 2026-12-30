#include "../checker_common.h"

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]), reference(argv[3]);
    int n;
    if (!input.integer(n) || n < 2 || n > 100) return checker::result(0, "bad input");
    vector<long long> a(n), b(n);
    for (auto &value : a) if (!input.integer(value)) return checker::result(0, "bad input");
    for (auto &value : b) if (!input.integer(value)) return checker::result(0, "bad input");
    string answer, expected;
    long long standard;
    if (!reference.word(expected) || !reference.integer(standard) ||
        (expected != "Yes" && expected != "No")) return checker::result(0, "bad reference");
    if (!output.word(answer) || (answer != "Yes" && answer != "No"))
        return checker::result(0, "expected Yes or No");
    if (answer == "No") {
        if (!output.done()) return checker::result(0, "extra output");
        return checker::result(expected == "No" ? 100 : 0);
    }
    if (expected == "No") return checker::result(0, "instance is impossible");
    long long operations;
    if (!output.integer(operations) || operations < 0) return checker::result(0, "bad operation count");
    if ((standard == 0 && operations > 0) || (standard > 0 && operations >= 2 * standard))
        return checker::result(0, "operation count earns zero");
    for (long long step = 0; step < operations; ++step) {
        int i, j;
        if (!output.integer(i) || !output.integer(j) || i < 1 || j <= i || j > n)
            return checker::result(0, "bad operation");
        --i; --j;
        long long old_i = a[i], old_j = a[j];
        a[i] = old_j - 1;
        a[j] = old_i + 1;
    }
    if (!output.done() || a != b) return checker::result(0, "wrong final sequence or extra output");
    if (operations == 0) return checker::result(100);
    if (standard == 0) return checker::result(0);
    double low = 60.0 * max(0.0, static_cast<double>(2 * standard - operations) / standard);
    return checker::result(checker::logarithmic_score(low, static_cast<double>(standard) / operations));
}
