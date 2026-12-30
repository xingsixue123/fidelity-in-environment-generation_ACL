#include "../checker_common.h"

using namespace std;
using checker::Input;

int main(int argc, char **argv) {
    if (argc != 4) return checker::result(0, "bad checker invocation");
    Input input(argv[1]), output(argv[2]);
    int n, m;
    if (!input.integer(n) || !input.integer(m) || n < 2 || m < 1)
        return checker::result(0, "bad input");
    vector<pair<int, int>> edges(m);
    for (auto &[u, v] : edges) {
        if (!input.integer(u) || !input.integer(v)) return checker::result(0, "bad input");
        --u; --v;
    }
    vector<unsigned char> selected(n);
    long long count = 0;
    for (int i = 0; i < n; ++i) {
        int value;
        if (!output.integer(value) || (value != 0 && value != 1))
            return checker::result(0, "selection must be binary");
        selected[i] = value;
        count += value;
    }
    if (!output.done()) return checker::result(0, "extra output");
    for (auto [u, v] : edges) if (selected[u] && selected[v])
        return checker::result(0, "selected edge");
    Input reference(argv[3]);
    long long target;
    if (!reference.integer(target) || target <= 0) return checker::result(0, "bad reference");
    double low = 60.0 * count / target;
    return checker::result(checker::logarithmic_score(low, static_cast<double>(count) / target));
}
