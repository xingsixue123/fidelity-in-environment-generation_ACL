#include "common.hpp"
int main(int argc, char **argv) {
    return checker(argc, argv, [](Reader& in, Reader& out, const char*) -> ld {
        int n=in.integer(1,100000), m=in.integer(1,100000);
        need(1LL*n*m<=100000); in.finish();
        int k=out.integer(0,1LL*n*m), small=min(n,m), big=max(n,m);
        vector<vector<int>> rows(big);
        vector<char> cells(n*m), pairs(small*small);
        for (int i=0;i<k;++i) {
            int r=out.integer(1,n)-1, c=out.integer(1,m)-1;
            need(!cells[r*m+c]); cells[r*m+c]=1;
            if (n<m) swap(r,c);
            rows[r].push_back(c);
        }
        out.finish();
        for (auto &v:rows) for (size_t i=0;i<v.size();++i)
            for (size_t j=0;j<i;++j) {
                int a=min(v[i],v[j]), b=max(v[i],v[j]), key=a*small+b;
                need(!pairs[key]); pairs[key]=1;
            }
        ld U=floorl(min({n*sqrtl(m)+m,m*sqrtl(n)+n,(ld)n*m}));
        ld low=100*min((ld)1,k/(1.5L*U));
        return logarithmic(low,k/(0.9L*U));
    });
}
