#include "../common.hpp"
using namespace std;
using checker::Reader;

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]), output(argv[2]);
        int n;
        if (!input.integer(n) || n < 1) return checker::finish(0);
        vector<int> a(n);
        for (int &v : a) if (!input.integer(v)) return checker::finish(0);
        int x;
        long long m;
        if (!output.integer(x) || !output.integer(m) || x < 1 || x > n || m < 0 || m > 230LL*n)
            return checker::finish(0, "invalid header");
        for (long long i = 0; i < m; ++i) {
            int l, r, d;
            if (!output.integer(l) || !output.integer(r) || !output.integer(d) ||
                l < 1 || r > n || r-l+1 != x || (d != 0 && d != 1))
                return checker::finish(0, "invalid shift");
            --l; --r;
            if (d == 0) rotate(a.begin()+l, a.begin()+l+1, a.begin()+r+1);
            else rotate(a.begin()+l, a.begin()+r, a.begin()+r+1);
        }
        if (!output.finished()) return checker::finish(0, "trailing output");
        if (!is_sorted(a.begin(), a.end())) return checker::finish(0, "not sorted");
        long double low = 60.0L * max(0.0L, (230.0L*n-m)/(207.0L*n));
        return checker::finish(checker::logarithmic_minimize(m, 23LL*n, low));
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
