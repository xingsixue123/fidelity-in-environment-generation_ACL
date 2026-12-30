#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n,m;
        require(bool(in >> n >> m) && n >= 2 && n <= 10000 && m >= 1 && m <= 500000);
        vector<bool> chosen(n+1);
        int k=0;
        for (int i=1; i<=n; ++i) k+=(chosen[i]=out.integer(0,1));
        out.finish();
        for (int i=0,u,v; i<m; ++i) {
            require(bool(in >> u >> v) && u >= 1 && u <= n && v >= 1 && v <= n);
            require(!chosen[u] || !chosen[v]);
        }
        return maximize(k,reference(ref));
    });
}
