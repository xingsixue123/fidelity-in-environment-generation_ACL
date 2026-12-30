#include "common.hpp"
int main(int argc, char** argv) {
    return checked_main(argc, argv, [](Reader& in, Reader& out, const char* ref) -> long double {
        int n=in.integer(1,200000);
        vector<int> a(n);
        for (auto& v:a) v=in.integer(0,n-1);
        int m=in.integer(1,600000),R=out.integer(0,m);
        long long energy=0;
        for (int k=0;k<m;++k) {
            int x=in.integer(0,n-1),y=in.integer(0,n-1);
            if (k<R) {
                swap(a[x],a[y]);
                int u=out.integer(0,n-1),v=out.integer(0,n-1);
                swap(a[u],a[v]); energy+=abs(u-v);
            }
        }
        long long V=energy*R;
        require(out.integer(0,LLONG_MAX)==V); out.end();
        for (int i=0;i<n;++i) require(a[i]==i);
        if (V==0) return 100;
        Reader r(ref); long long B=r.integer(0,LLONG_MAX),H=r.integer(0,B); r.end();
        // The statement leaves the zero-width lower band undefined. Preserve
        // the 60-point target and the usual logarithmic reward for improvement.
        if (B==H) return V>H ? 0 : min(100.L,60+logl((long double)H/V));
        if (V>=H) return 60.L*max(0.L,(long double)B-V)/(B-H);
        require(H>0);
        return min(100.L,60+logl((long double)H/V));
    });
}
