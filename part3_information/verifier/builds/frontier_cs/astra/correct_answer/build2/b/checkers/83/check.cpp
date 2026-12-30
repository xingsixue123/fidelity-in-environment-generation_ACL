#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(1,1000000); in.finish();
        vector<signed char> f(n+1); int sum=0,M=0;
        for(int i=1;i<=n;++i) {
            int v=out.integer(-1,1); need(v!=0); f[i]=v;
            sum+=v; M=max(M,abs(sum));
        }
        out.finish(); need(f[1]==1);
        vector<int> spf(n+1);
        for(int i=2;i<=n;++i) {
            if(!spf[i]) {
                spf[i]=i;
                if(1LL*i*i<=n) for(int j=i*i;j<=n;j+=i) if(!spf[j]) spf[j]=i;
            }
            if(spf[i]!=i) need(f[i]==f[spf[i]]*f[i/spf[i]]);
        }
        Reader r(ref); need(r.integer()==n); ld R=r.integer(1,n); r.finish();
        return logarithmic(60*R/M,R/M);
    });
}
