#include "common.hpp"

double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(2,100);vector<long long>a(n),b(n);for(auto&v:a)v=in.integer();for(auto&v:b)v=in.integer();
    bool possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
    if(n==2)possible=a==b || (a[1]-1==b[0] && a[0]+1==b[1]);
    string answer=out.token();
    if(answer=="No"){out.eof();return possible?0:100;}
    require(answer=="Yes" && possible);long long m=out.integer();require(m>=0);
    if(m==0){out.eof();require(a==b);return 100;}
    long long stdm=ref.integer();require(stdm>=0);
    // At and beyond twice the reference, the score is necessarily zero.
    if(stdm==0 && m>0)return 0;
    if(stdm>0 && (__int128)m>=2*(__int128)stdm)return 0;
    require(m<=10000000); // A further resource guard; supplied references are far smaller.
    for(long long k=0;k<m;k++){int i=out.bounded(1,n)-1,j=out.bounded(i+2,n)-1;long long x=a[i],y=a[j];a[i]=y-1;a[j]=x+1;}
    out.eof();require(a==b);
    double low=60*max(0.0,(2.0*stdm-m)/stdm);return low<=60?low:min(100.0,60+log((double)stdm/m));
}
