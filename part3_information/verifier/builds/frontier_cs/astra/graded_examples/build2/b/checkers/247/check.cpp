#include "common.hpp"
double solve(Reader& in,Reader& out,Reader& ref) {
    int n=in.integer(2,100); vector<long long> a(n),b(n);
    for(auto& v:a) v=in.integer(-1000000000,1000000000);
    for(auto& v:b) v=in.integer(-1000000000,1000000000);
    bool possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
    if(n==2) possible=(a==b || (a[1]-1==b[0] && a[0]+1==b[1]));
    string verdict=out.token(3);
    if(verdict=="No") { out.end(); return possible ? 0 : 100; }
    require(verdict=="Yes" && possible);
    long long standard=ref.integer(0,LLONG_MAX/2),m=out.integer(0,LLONG_MAX);
    // Such counts cannot earn positive points, irrespective of feasibility.
    if(m>0 && (standard==0 || m>=2*standard)) return 0;
    for(long long k=0;k<m;k++) {
        int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
        long long old=a[i]; a[i]=a[j]-1; a[j]=old+1;
    }
    out.end(); require(a==b);
    if(m==0) return 100;
    double low=60.0*(2*standard-m)/standard;
    return low<=60 ? low : min(100.0,60+log((double)standard/m));
}
