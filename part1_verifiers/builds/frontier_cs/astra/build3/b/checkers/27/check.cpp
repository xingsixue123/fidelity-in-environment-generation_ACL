#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char*) -> long double {
    int n=in.integer(1,100000), m=in.integer(1,100000);
    require(1LL*n*m<=100000);
    int k=out.integer(0,n*m);
    // Each pair on the smaller axis can occur in at most one column.
    int a=min(n,m), b=max(n,m);
    vector<vector<int>> cols(b);
    vector<unsigned char> cells(n*m), pairs(a*a);
    for (int i=0;i<k;++i) {
        int r=out.integer(1,n)-1,c=out.integer(1,m)-1;
        require(!cells[r*m+c]); cells[r*m+c]=1;
        if (n>m) swap(r,c);
        for (int t:cols[c]) {
            int p=min(t,r)*a+max(t,r);
            require(!pairs[p]); pairs[p]=1;
        }
        cols[c].push_back(r);
    }
    out.finish();
    long double u=floorl(min({n*sqrtl(m)+m,m*sqrtl(n)+n,(long double)n*m}));
    long double low=100.L*k/(1.5L*u);
    return low<=60 ? low : upper_score(k/(0.9L*u));
}); }
