#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(1,1000000);
    vector<int> spf(n+1),primes;vector<int8_t> f(n+1);
    int sum=0,best=0;
    for(int i=1;i<=n;++i) {
        int x=out.integer(-1,1);require(x!=0);f[i]=x;
        if(i==1) require(x==1);
        else {
            if(!spf[i])spf[i]=i,primes.push_back(i);
            if(spf[i]!=i)require(x==f[spf[i]]*f[i/spf[i]]);
            for(int p:primes) {if(p>spf[i] || 1LL*p*i>n)break;spf[p*i]=p;}
        }
        sum+=x;best=max(best,abs(sum));
    }
    out.finish();Reader ref(path);int r=ref.integer(1,n);ref.finish();
    return min_score(best,r);
}); }
