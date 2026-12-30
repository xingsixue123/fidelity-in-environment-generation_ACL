#include "common.hpp"

double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(1,200000);vector<int>s(n);for(int& v:s)v=in.bounded(0,n-1);
    int m=in.bounded(1,600000),rounds=out.bounded(0,m);long long energy=0;
    for(int i=0;i<m;i++) {
        int x=in.bounded(0,n-1),y=in.bounded(0,n-1);
        if(i<rounds) {swap(s[x],s[y]);int u=out.bounded(0,n-1),v=out.bounded(0,n-1);swap(s[u],s[v]);energy+=abs(u-v);}
    }
    long long V=rounds*energy;require(out.integer()==V);out.eof();for(int i=0;i<n;i++)require(s[i]==i);
    if(V==0)return 100;
    double B=ref.real(),H=ref.real();require(B>=H && H>=0);
    if(B==H)return V<=H?60:0;
    double low=60*max(0.0,(B-V)/(B-H));if(low<=60)return low;
    require(H>0);return min(100.0,60+log(H/V));
}
