#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]),out(a[2]); int n=in.integer(1,1000000);
        vector<signed char> f(n+1);
        int sum=0,M=0;
        for(int i=1;i<=n;++i) {
            int x=out.integer(-1,1); require(x!=0); f[i]=x;
            sum+=x; M=max(M,abs(sum));
        }
        out.end(); require(f[1]==1);
        vector<int> spf(n+1);
        for(int p=2;p<=n;++p) if(!spf[p]) {
            spf[p]=p;
            if(1LL*p*p<=n) for(int j=p*p;j<=n;j+=p) if(!spf[j]) spf[j]=p;
        }
        for(int i=2;i<=n;++i) require(f[i]==f[spf[i]]*f[i/spf[i]]);
        Reader ref(a[3]); long long R=ref.integer(1,n);
        return min_score(M,R);
    });
}
