#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(1,10000000); in.finish();
        int minimum=sqrt(n/2), universe=1;
        while(universe<=n) universe*=2;
        int m=out.integer(minimum,n);
        need(1LL*m*(m-1)/2<=universe-1);
        vector<int> a(m); vector<unsigned char> seen(universe);
        for(auto &x:a) { x=out.integer(1,n); need(!seen[x]); seen[x]=1; }
        out.finish(); fill(seen.begin(),seen.end(),0);
        for(int i=0;i<m;++i) for(int j=0;j<i;++j) {
            int x=a[i]^a[j]; need(!seen[x]); seen[x]=1;
        }
        Reader r(ref); need(r.integer()==n); ld R=r.integer(1,n); r.finish();
        return logarithmic(60*m/R,m/R);
    });
}
