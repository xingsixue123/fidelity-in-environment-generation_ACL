#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream& ref) -> long double {
        int n;
        require(bool(in >> n) && n >= 1 && n <= 1000000);
        vector<int8_t> f(n+1);
        int prefix=0, maximum=0;
        for (int i=1; i<=n; ++i) {
            int v=out.integer(-1,1);
            require(v != 0);
            f[i]=v;
            prefix+=v;
            maximum=max(maximum,abs(prefix));
        }
        out.finish();
        require(f[1] == 1);
        vector<int> factor(n+1);
        for (int p=2; p<=n; ++p) if (!factor[p]) {
            factor[p]=p;
            if (1LL*p*p <= n) for (int j=p*p; j<=n; j+=p) if (!factor[j]) factor[j]=p;
        }
        for (int i=2; i<=n; ++i) require(f[i] == f[factor[i]]*f[i/factor[i]]);
        return minimize(maximum,reference(ref));
    });
}
