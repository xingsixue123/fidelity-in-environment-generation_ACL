#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]),ref(p[3]);int n=in.bounded(1,200000);vector<int>a(n);for(int &v:a)v=in.bounded(0,n-1);int m=in.bounded(1,600000),r=out.bounded(0,m);long long cost=0;
 for(int i=0;i<r;i++){int x=in.bounded(0,n-1),y=in.bounded(0,n-1);swap(a[x],a[y]);int u=out.bounded(0,n-1),v=out.bounded(0,n-1);swap(a[u],a[v]);cost+=abs(u-v);}
 long long V=cost*r;require(out.integer()==V);out.end();for(int i=0;i<n;i++)require(a[i]==i);if(V==0)return 100.0;
 double B=ref.real(),H=ref.real();require(B>=H&&H>=0);
 if(B==H){if(V>H)return 0.0;if(V==H)return 60.0;return upper(H/V);}
 double low=60*max(0.0,(B-V)/(B-H));return low<=60?low:upper(H/V);
 });}
