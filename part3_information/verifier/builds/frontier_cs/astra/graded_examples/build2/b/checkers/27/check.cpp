#include "common.hpp"
double solve(Reader& in,Reader& out,Reader&) {
    int n=in.integer(1,100000),m=in.integer(1,100000);
    require(1LL*n*m<=100000);
    int k=out.integer(0,n*m), a=min(n,m), b=max(n,m);
    vector<vector<int>> columns(b);
    vector<unsigned char> cells(a*b), pairs(a*a);
    for(int i=0;i<k;i++) {
        int r=out.integer(1,n)-1,c=out.integer(1,m)-1;
        if(n>m) swap(r,c);
        require(!cells[r*b+c]); cells[r*b+c]=1;
        for(int t:columns[c]) {
            int key=min(r,t)*a+max(r,t);
            require(!pairs[key]); pairs[key]=1;
        }
        columns[c].push_back(r);
    }
    out.end();
    double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));
    double low=100*min(1.0,k/(1.5*U));
    return low<=60 ? low : min(100.0,60+log(k/(0.9*U)));
}
