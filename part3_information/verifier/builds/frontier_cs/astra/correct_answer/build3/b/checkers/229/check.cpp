#include "common.hpp"
ld check(Reader& in,Reader& out,const char*) {
    int n=in.integer(1,200000); ll x=in.integer(0,1000000000);
    vector<ll> t(n),diff(n+1),tails;
    for(ll& a:t) a=in.integer(1,1000000000);
    int claimed=out.integer(1,n);
    for(int i=0;i<10;++i) {
        int l=out.integer(1,n)-1,r=out.integer(l+1,n); ll d=out.integer(-x,x);
        diff[l]+=d; diff[r]-=d;
    }
    out.end(); ll add=0;
    for(int i=0;i<n;++i) {
        add+=diff[i]; ll a=t[i]+add;
        auto it=lower_bound(tails.begin(),tails.end(),a);
        if(it==tails.end()) tails.push_back(a); else *it=a;
    }
    need(claimed==(int)tails.size());
    return 5LL*claimed<=3LL*n?100.L*claimed/n:upper(claimed/(.6L*n));
}
