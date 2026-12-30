#include "common.hpp"
using namespace checker;
int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream&) -> long double {
        int n;
        long long x;
        require(bool(in >> n >> x) && n >= 1 && n <= 200000 && x >= 0 && x <= 1000000000);
        vector<long long> a(n), difference(n+1), tails;
        for (auto& v : a) require(bool(in >> v));
        int claim=out.integer(1,n);
        for (int i=0; i<10; ++i) {
            int l=out.integer(1,n)-1, r=out.integer(l+1,n);
            long long d=out.integer(-x,x);
            difference[l]+=d;
            difference[r]-=d;
        }
        out.finish();
        long long change=0;
        for (int i=0; i<n; ++i) {
            change+=difference[i];
            long long v=a[i]+change;
            auto p=lower_bound(tails.begin(),tails.end(),v);
            if (p == tails.end()) tails.push_back(v); else *p=v;
        }
        require((int)tails.size() == claim);
        return lowerBand(100.0L*claim/n,claim/(0.6L*n));
    });
}
