#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char*)->ld {
        int n=in.integer(1,200000); i64 x=in.integer(0,1000000000);
        vector<i64> a(n),diff(n+1);
        for(auto &v:a) v=in.integer(1,1000000000);
        in.finish(); int claimed=out.integer(1,n);
        for(int i=0;i<10;++i) {
            int l=out.integer(1,n)-1,r=out.integer(l+1,n);
            i64 d=out.integer(-x,x); diff[l]+=d; diff[r]-=d;
        }
        out.finish(); vector<i64> tails; i64 delta=0;
        for(int i=0;i<n;++i) {
            delta+=diff[i]; i64 v=a[i]+delta;
            auto it=lower_bound(tails.begin(),tails.end(),v);
            if(it==tails.end()) tails.push_back(v); else *it=v;
        }
        int len=tails.size(); need(len==claimed);
        return logarithmic(100.L*len/n,len/(0.6L*n));
    });
}
