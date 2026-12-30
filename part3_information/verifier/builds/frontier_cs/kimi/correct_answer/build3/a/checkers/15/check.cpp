#include "../common.hpp"
using namespace std;
using checker::Reader;

static void apply(vector<int> &p, int x, int y) {
    vector<int> result;
    result.reserve(p.size());
    result.insert(result.end(), p.end() - y, p.end());
    result.insert(result.end(), p.begin() + x, p.end() - y);
    result.insert(result.end(), p.begin(), p.begin() + x);
    p.swap(result);
}

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]), output(argv[2]);
        int n;
        if (!input.integer(n)) return checker::finish(0);
        vector<int> original(n);
        for (int &v : original) if (!input.integer(v)) return checker::finish(0);
        vector<int> target(n);
        iota(target.begin(), target.end(), 1);
        long long inversions = 0;
        for (int i = 0; i < n; ++i) for (int j = i + 1; j < n; ++j)
            inversions += original[i] > original[j];
        if (n == 3 && (inversions & 1)) {
            target = original;
            apply(target, 1, 1);
            if (original < target) target = original;
        }
        long long operations;
        if (!output.integer(operations) || operations < 0 || operations > 4LL * n)
            return checker::finish(0, "invalid operation count");
        vector<int> current = original;
        for (long long i = 0; i < operations; ++i) {
            int x, y;
            if (!output.integer(x) || !output.integer(y) || x <= 0 || y <= 0 || x + y >= n)
                return checker::finish(0, "invalid operation");
            apply(current, x, y);
        }
        if (!output.finished()) return checker::finish(0, "trailing output");
        if (current != target) return checker::finish(0, "not the lexicographically smallest reachable permutation");
        long double low = 60.0L * max(0.0L, (4.0L*n - operations) / (2.0L*n - 1));
        return checker::finish(checker::logarithmic_minimize(operations, 2LL*n+1, low));
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
