#include "common.hpp"
int main(int argc, char** argv) {
    return checked_main(argc, argv, [](Reader& in, Reader& out, const char*) -> long double {
        int n = in.integer(1,100000), m = in.integer(1,100000);
        require(1LL*n*m <= 100000);
        int k = out.integer(0,n*m);
        bool transpose = n < m;
        int rows = max(n,m), cols = min(n,m);
        vector<vector<int>> cells(rows);
        vector<bool> used(n*m);
        for (int i=0;i<k;++i) {
            int r=out.integer(1,n)-1, c=out.integer(1,m)-1;
            require(!used[r*m+c]); used[r*m+c]=true;
            if (transpose) swap(r,c);
            cells[r].push_back(c);
        }
        out.end();
        vector<bool> pairs(cols*cols);
        for (auto& row: cells) for (size_t i=0;i<row.size();++i) for (size_t j=0;j<i;++j) {
            int a=min(row[i],row[j]),b=max(row[i],row[j]);
            require(!pairs[a*cols+b]); pairs[a*cols+b]=true;
        }
        long double U=floorl(min({n*sqrtl(m)+m,m*sqrtl(n)+n,(long double)n*m}));
        return max_score(k,0.9L*U);
    });
}
