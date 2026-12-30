#include "../common.hpp"
double check(int argc,char**argv) {
    if (argc!=4) throw Bad{};
    int n=input_int(argv[1]);
    Tokens out(argv[2]);
    vector<int> spf(n+1),f(n+1);
    for (int i=2;i<=n;i++) {
        if (!spf[i]) {
            spf[i]=i;
            if (1LL*i*i<=n) for (int j=i*i;j<=n;j+=i) if (!spf[j]) spf[j]=i;
        }
    }
    int prefix=0,M=0;
    for (int i=1;i<=n;i++) {
        long long x=out.integer();
        if (x!=1 && x!=-1) throw Bad{};
        if (i==1 && x!=1) throw Bad{};
        if (i>1 && spf[i]!=i && x!=f[spf[i]]*f[i/spf[i]]) throw Bad{};
        f[i]=(int)x;
        prefix+=f[i];
        M=max(M,abs(prefix));
    }
    out.end();
    double low=60.0*7/M;
    if (low<=60) return low;
    return min(100.0,60+log(7.0/M));
}
int main(int argc,char**argv) {
    try { points(check(argc,argv)); }
    catch (...) { points(0); }
}
