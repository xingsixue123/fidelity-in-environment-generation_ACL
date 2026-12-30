#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char*) -> long double {
    int n; require(bool(in>>n) && n>=1 && n<=200000);
    vector<int> a(n);
    for (int& x:a) require(bool(in>>x) && x>=0 && x<n);
    int m; require(bool(in>>m) && m>=1 && m<=600000);
    int rounds=out.integer(0,m);
    long long cost=0;
    for (int i=0;i<rounds;++i) {
        int x,y; require(bool(in>>x>>y) && x>=0 && x<n && y>=0 && y<n);
        swap(a[x],a[y]);
        int u=out.integer(0,n-1),v=out.integer(0,n-1);
        swap(a[u],a[v]); cost+=abs(u-v);
    }
    long long value=out.integer(0,LLONG_MAX);
    out.finish();
    require(value==cost*rounds);
    for (int i=0;i<n;++i) require(a[i]==i);
    if (value==0) return 100;
    constexpr long double b=3300000000000000.L,h=10000000000000.L;
    if (value>=h) return 60*max(0.L,(b-value)/(b-h));
    return min(100.L,60+logl(h/value));
}); }
