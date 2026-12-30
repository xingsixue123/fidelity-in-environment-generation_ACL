#include "common.hpp"
ld check(Reader& in,Reader& out,const char* ref) {
    // Several supplied inputs exceed the statement's A_i<=100 (up to 110).
    // Accept their integer data literally; wide arithmetic also prevents wrap.
    int n=in.integer(2,100); vector<__int128> a(n),b(n);
    for(auto& x:a) x=in.integer();
    for(auto& x:b) x=in.integer();
    bool possible=accumulate(a.begin(),a.end(),__int128(0))==accumulate(b.begin(),b.end(),__int128(0));
    if(n==2) possible=(a==b || (a[1]-1==b[0] && a[0]+1==b[1]));
    string verdict=out.token();
    if(verdict=="No") { out.end(); return possible?0:100; }
    need(verdict=="Yes" && possible);
    ll m=out.integer(0);
    if(m==0) { out.end(); need(a==b); return 100; }
    Reader r(ref); ll standard=r.integer(0,1000000000); r.end();
    // These counts necessarily earn zero, irrespective of the remaining tokens.
    if(standard==0 || m>=2*standard) return 0;
    for(ll k=0;k<m;++k) {
        int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
        auto ai=a[i]; a[i]=a[j]-1; a[j]=ai+1;
    }
    out.end(); need(a==b);
    return m>=standard?60.L*(2*standard-m)/standard:upper(ld(standard)/m);
}
