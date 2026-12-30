#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]); int n; need(bool(in>>n));
    Reader out(argv[2]); vector<int8_t> f(n+1); int sum=0,M=0;
    for(int i=1;i<=n;i++) { int v=out.integer(-1,1); need(v!=0); f[i]=v; sum+=v; M=max(M,abs(sum)); }
    out.finish(); need(f[1]==1);
    vector<int> spf(n+1);
    for(int p=2;p<=n;p++) if(!spf[p]) {
        spf[p]=p;
        if(1LL*p*p<=n) for(int j=p*p;j<=n;j+=p) if(!spf[j])spf[j]=p;
    }
    for(int i=2;i<=n;i++) need(f[i]==f[spf[i]]*f[i/spf[i]]);
    Reader ref(argv[3]); int R=ref.integer(1,n); return min_score(M,R);
});}
