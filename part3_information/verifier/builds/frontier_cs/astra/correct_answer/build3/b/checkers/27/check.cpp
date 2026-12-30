#include "common.hpp"
ld check(Reader& in,Reader& out,const char*) {
    int n=in.integer(1,100000),m=in.integer(1,100000); need(1LL*n*m<=100000);
    int k=out.integer(0,1LL*n*m);
    // Pair rows in each column after making the row dimension the smaller one.
    int h=min(n,m),w=max(n,m);
    vector<vector<int>> cols(w); vector<char> cells(n*m);
    for(int i=0;i<k;++i) {
        int r=out.integer(1,n)-1,c=out.integer(1,m)-1;
        need(!cells[r*m+c]); cells[r*m+c]=1;
        if(n>m) swap(r,c);
        cols[c].push_back(r);
    }
    out.end(); vector<char> seen(h*h);
    for(auto& v:cols) for(int i=0;i<(int)v.size();++i) for(int j=0;j<i;++j) {
        int a=min(v[i],v[j]),b=max(v[i],v[j]);
        need(!seen[a*h+b]); seen[a*h+b]=1;
    }
    ld U=floorl(min({n*sqrtl(m)+m,m*sqrtl(n)+n,ld(n)*m}));
    return 10LL*k<=9*U?100.L*k/(1.5L*U):upper(k/(.9L*U));
}
