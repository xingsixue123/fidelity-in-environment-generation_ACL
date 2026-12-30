#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char*) -> long double {
    int n; long long x; require(bool(in>>n>>x) && n>=1 && n<=200000 && x>=0 && x<=1000000000);
    vector<long long> a(n),delta(n+1);
    for (auto& t:a) require(bool(in>>t));
    int claim=out.integer(1,n);
    for (int i=0;i<10;++i) {
        int l=out.integer(1,n)-1,r=out.integer(l+1,n);
        long long d=out.integer(-x,x);
        delta[l]+=d; delta[r]-=d;
    }
    out.finish();
    vector<long long> tails;
    long long shift=0;
    for (int i=0;i<n;++i) {
        shift+=delta[i]; long long v=a[i]+shift;
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if (it==tails.end()) tails.push_back(v); else *it=v;
    }
    require(claim==int(tails.size()));
    if (5LL*claim<=3LL*n) return 100.L*claim/n;
    return min(100.L,60+logl(claim/(0.6L*n)));
}); }
