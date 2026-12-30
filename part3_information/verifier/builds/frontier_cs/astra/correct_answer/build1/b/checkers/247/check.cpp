#include "common.hpp"
int main(int argc, char** argv) {
    return checked_main(argc, argv, [](Reader& in, Reader& out, const char* ref) -> long double {
        int n=in.integer(2,100);
        vector<long long> a(n),b(n);
        // The supplied official cases include initial values outside [1,100].
        // Operations impose no value bounds; accept those trusted input values.
        for (auto& v:a) v=in.integer(-1000000000,1000000000);
        for (auto& v:b) v=in.integer(-1000000000,1000000000);
        bool possible;
        if (n==2) possible=a==b || (b[0]==a[1]-1 && b[1]==a[0]+1);
        else possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
        string verdict=out.word();
        if (verdict=="No") { out.end(); require(!possible); return 100; }
        require(verdict=="Yes" && possible);
        long long m=out.integer(0,LLONG_MAX);
        Reader r(ref); long long standard=r.integer(0,LLONG_MAX/2); r.end();
        // Every count at least 2*standard has zero score, even when valid.
        // Avoid unbounded work on arbitrarily long operation lists.
        if (m>0 && (standard==0 || m>=2*standard)) return 0;
        for (long long k=0;k<m;++k) {
            int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
            long long ai=a[i],aj=a[j]; a[i]=aj-1; a[j]=ai+1;
        }
        out.end(); require(a==b);
        if (m==0) return 100;
        if (m>=standard) return 60.L*(2*standard-m)/standard;
        return min(100.L,60+logl((long double)standard/m));
    });
}
