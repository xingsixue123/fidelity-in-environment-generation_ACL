#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]);int n=in.bounded(1,200000);long long x=in.integer();require(x>=0&&x<=1000000000);vector<long long>a(n),diff(n+1),lis;
 for(long long &v:a)v=in.integer();int claimed=out.bounded(1,n);
 for(int i=0;i<10;i++){int l=out.bounded(1,n)-1,r=out.bounded(l+1,n);long long d=out.integer();require(d>=-x&&d<=x);diff[l]+=d;diff[r]-=d;}out.end();
 long long add=0;for(int i=0;i<n;i++){add+=diff[i];long long v=a[i]+add;auto it=lower_bound(lis.begin(),lis.end(),v);if(it==lis.end())lis.push_back(v);else *it=v;}
 require((int)lis.size()==claimed);double low=100.0*claimed/n;return low<=60?low:upper(claimed/(0.6*n));
 });}
