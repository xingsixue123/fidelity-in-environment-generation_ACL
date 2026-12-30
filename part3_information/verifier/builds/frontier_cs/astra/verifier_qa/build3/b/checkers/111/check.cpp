#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char* ref) -> long double {
    int n; require(bool(in>>n) && n>=1 && n<=10000000);
    int m=out.integer(0,n), universe=1;
    while (universe<=n) universe*=2;
    require(1LL*m*(m-1)/2<=universe-1);
    vector<int> a(m);
    vector<unsigned char> present(n+1), seen(universe);
    for (int& x:a) { x=out.integer(1,n); require(!present[x]); present[x]=1; }
    out.finish();
    for (int i=0;i<m;++i) for (int j=0;j<i;++j) {
        int v=a[i]^a[j]; require(!seen[v]); seen[v]=1;
    }
    return maximize(m, reference(ref));
}); }
