#include "common.hpp"
double solve(Reader& in,Reader& out,Reader&) {
    int n=in.integer(1,200000); long long x=in.integer(0,1000000000);
    vector<long long> a(n),diff(n+1),tails;
    for(auto& v:a) v=in.integer();
    int claimed=out.integer(1,n);
    for(int i=0;i<10;i++) {
        int l=out.integer(1,n)-1,r=out.integer(l+1,n);
        long long d=out.integer(-x,x); diff[l]+=d;diff[r]-=d;
    }
    out.end(); long long acc=0;
    for(int i=0;i<n;i++) {
        acc+=diff[i]; long long v=a[i]+acc;
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end()) tails.push_back(v); else *it=v;
    }
    int len=tails.size(); require(claimed==len);
    return len<=0.6*n ? 100.0*len/n : min(100.0,60+log(len/(0.6*n)));
}
