#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char*) -> long double {
    int n=in.integer(1,200000);long long x=in.integer(0,1000000000);
    vector<long long>a(n),delta(n+1),tails;
    for(auto& v:a)v=in.integer(1,1000000000);
    int claimed=out.integer(1,n);
    for(int i=0;i<10;++i) {
        int l=out.integer(1,n)-1,r=out.integer(l+1,n);long long d=out.integer(-x,x);
        delta[l]+=d;delta[r]-=d;
    }
    out.finish();long long shift=0;
    for(int i=0;i<n;++i) {
        shift+=delta[i];long long v=a[i]+shift;
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end())tails.push_back(v);else *it=v;
    }
    int len=tails.size();require(claimed==len);
    return 5LL*len<=3LL*n ? 100.L*len/n : upper_score(len/(0.6L*n));
}); }
