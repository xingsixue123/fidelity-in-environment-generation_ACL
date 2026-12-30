#include "common.hpp"
int main(int argc, char** argv) {
    return checked_main(argc, argv, [](Reader& in, Reader& out, const char*) -> long double {
        int n=in.integer(1,200000); long long x=in.integer(0,1000000000);
        vector<long long> t(n),diff(n+1);
        for (auto& v:t) v=in.integer(1,1000000000);
        int claimed=out.integer(1,n);
        for (int k=0;k<10;++k) {
            int l=out.integer(1,n)-1,r=out.integer(l+1,n);
            long long d=out.integer(-x,x); diff[l]+=d; diff[r]-=d;
        }
        out.end();
        vector<long long> tails;
        long long add=0;
        for (int i=0;i<n;++i) {
            add+=diff[i]; long long v=t[i]+add;
            auto it=lower_bound(tails.begin(),tails.end(),v);
            if (it==tails.end()) tails.push_back(v); else *it=v;
        }
        require((int)tails.size()==claimed);
        return max_score(claimed,0.6L*n);
    });
}
