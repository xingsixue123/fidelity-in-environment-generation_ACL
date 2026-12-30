#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char*) -> long double {
    int n; require(bool(in>>n) && n>=1 && n<=1000000);
    vector<int> spf(n+1);
    for (int i=2;i<=n;++i) if (!spf[i]) {
        spf[i]=i;
        if (1LL*i*i<=n) for (int j=i*i;j<=n;j+=i) if (!spf[j]) spf[j]=i;
    }
    vector<signed char> f(n+1);
    int sum=0, worst=0;
    for (int i=1;i<=n;++i) {
        int v=out.integer(-1,1); require(v!=0);
        f[i]=v;
        if (i==1) require(v==1);
        else require(v==f[spf[i]]*f[i/spf[i]]);
        sum+=v; worst=max(worst,abs(sum));
    }
    out.finish();
    return worst>=7 ? 420.L/worst : min(100.L,60+logl(7.L/worst));
}); }
