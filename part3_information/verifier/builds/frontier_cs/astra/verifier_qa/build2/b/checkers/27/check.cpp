#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream&) -> long double {
        int n, m;
        require(bool(in >> n >> m) && n > 0 && m > 0 && 1LL*n*m <= 100000);
        int k = out.integer(0, n*m), small = min(n,m), large = max(n,m);
        vector<vector<int>> columns(large);
        vector<bool> cells(n*m, false), pairs(small*small, false);
        for (int i = 0; i < k; ++i) {
            int r = out.integer(1,n)-1, c = out.integer(1,m)-1;
            require(!cells[r*m+c]);
            cells[r*m+c] = true;
            if (n > m) swap(r,c);
            columns[c].push_back(r);
        }
        out.finish();
        for (auto& col : columns) {
            sort(col.begin(), col.end());
            for (size_t i=0; i<col.size(); ++i) for (size_t j=0; j<i; ++j) {
                int p = col[j]*small+col[i];
                require(!pairs[p]);
                pairs[p] = true;
            }
        }
        long double u = floorl(min({n*sqrtl(m)+m, m*sqrtl(n)+n, (long double)n*m}));
        long double low = 100 * min(1.0L, k/(1.5L*u));
        return lowerBand(low, k/(0.9L*u));
    });
}
