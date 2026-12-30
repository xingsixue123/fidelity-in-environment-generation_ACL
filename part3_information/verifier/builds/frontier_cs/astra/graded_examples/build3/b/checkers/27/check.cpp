#include "common.hpp"

double check(Reader& in,Reader& out,Reader&) {
    int n=in.bounded(1,100000),m=in.bounded(1,100000); require(1LL*n*m<=100000);
    int k=out.bounded(0,n*m); bool trans=n>m; int small=min(n,m),large=max(n,m);
    vector<vector<int>> rows(large);
    for(int i=0;i<k;i++) { int r=out.bounded(1,n)-1,c=out.bounded(1,m)-1; if(trans) swap(r,c); rows[c].push_back(r); }
    out.eof(); vector<unsigned char> seen(small*small);
    for(auto& row:rows) {
        sort(row.begin(),row.end()); require(adjacent_find(row.begin(),row.end())==row.end());
        for(int i=0;i<(int)row.size();i++) for(int j=0;j<i;j++) { int key=row[j]*small+row[i]; require(!seen[key]); seen[key]=1; }
    }
    double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));
    double low=100*min(1.0,k/(1.5*U)); return low<=60?low:min(100.0,60+log(k/(.9*U)));
}
