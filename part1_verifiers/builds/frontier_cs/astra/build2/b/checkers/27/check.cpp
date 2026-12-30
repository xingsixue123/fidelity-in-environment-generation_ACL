#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]), out(a[2]);
        int n = in.integer(1,100000), m = in.integer(1,100000);
        require(1LL*n*m <= 100000);
        int k = out.integer(0,n*m);
        bool transpose = n > m;
        int small = min(n,m), large = max(n,m);
        vector<vector<int>> columns(large);
        vector<unsigned char> used(n*m), pairs(small*small);
        for (int i=0;i<k;++i) {
            int r=out.integer(1,n)-1, c=out.integer(1,m)-1;
            require(!used[r*m+c]); used[r*m+c]=1;
            if (transpose) swap(r,c);
            columns[c].push_back(r);
        }
        out.end();
        for (auto &col: columns) for (size_t i=0;i<col.size();++i)
            for (size_t j=0;j<i;++j) {
                int u=min(col[i],col[j]), v=max(col[i],col[j]);
                require(!pairs[u*small+v]); pairs[u*small+v]=1;
            }
        long double U=floorl(min({n*sqrtl(m)+m,m*sqrtl(n)+n,(long double)n*m}));
        long double low=100.L*k/(1.5L*U);
        return low<=60 ? low : min(100.L,60+logl(k/(0.9L*U)));
    });
}
