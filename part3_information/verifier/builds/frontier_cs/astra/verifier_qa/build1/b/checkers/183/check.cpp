#include "common.hpp"
using namespace grading;
int main(int argc, char **argv) { return run(argc, argv, [](char **a) -> long double {
    Reader in(a[1]), out(a[2]), ref(a[3]);
    int n = in.integer(2, 10000), m = in.integer(1, 500000);
    int R = ref.integer(1, n); ref.end();
    vector<unsigned char> selected(n+1);
    int count = 0;
    for (int i = 1; i <= n; ++i) count += selected[i] = out.integer(0, 1);
    out.end();
    for (int i = 0; i < m; ++i) {
        int u = in.integer(1, n), v = in.integer(1, n);
        require(!selected[u] || !selected[v]);
    }
    return maxScore(count, R);
}); }
