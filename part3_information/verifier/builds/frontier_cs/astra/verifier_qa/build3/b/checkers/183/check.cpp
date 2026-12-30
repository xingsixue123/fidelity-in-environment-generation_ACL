#include "common.hpp"
using namespace grading;
int main(int argc, char** argv) { return run(argc, argv, [](istream& in, Output& out, const char* ref) -> long double {
    int n,m; require(bool(in>>n>>m) && n>=2 && n<=10000 && m>=1 && m<=500000);
    vector<int> a(n+1); int k=0;
    for (int i=1;i<=n;++i) { a[i]=out.integer(0,1); k+=a[i]; }
    out.finish();
    for (int i=0;i<m;++i) {
        int u,v; require(bool(in>>u>>v) && u>=1 && u<=n && v>=1 && v<=n);
        require(!(a[u] && a[v]));
    }
    return maximize(k, reference(ref));
}); }
