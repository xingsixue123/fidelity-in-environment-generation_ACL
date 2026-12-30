#include "common.hpp"

double check(Reader& in,Reader& out,Reader&) {
    int n=in.bounded(1,200000);long long x=in.integer();require(x>=0&&x<=1000000000);
    vector<long long>a(n),delta(n+1);for(auto&v:a)v=in.integer();int claim=out.bounded(1,n);
    for(int i=0;i<10;i++){int l=out.bounded(1,n)-1,r=out.bounded(l+1,n);long long d=out.integer();require(d>=-x&&d<=x);delta[l]+=d;delta[r]-=d;}
    out.eof();long long sum=0;vector<long long>tail;tail.reserve(n);
    for(int i=0;i<n;i++){sum+=delta[i];long long v=a[i]+sum;auto it=lower_bound(tail.begin(),tail.end(),v);if(it==tail.end())tail.push_back(v);else *it=v;}
    int len=tail.size();require(claim==len);double low=100.0*len/n;return low<=60?low:min(100.0,60+log(len/(.6*n)));
}
