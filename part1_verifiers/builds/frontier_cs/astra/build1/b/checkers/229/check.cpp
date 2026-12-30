#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]);int n;long long x;need(bool(in>>n>>x));vector<long long>a(n),diff(n+1);
    for(auto &v:a)need(bool(in>>v));
    Reader out(argv[2]);int claim=out.integer(1,n);
    for(int i=0;i<10;i++){
        int l=out.integer(1,n)-1,r=out.integer(l+1,n);long long d=out.integer(-x,x);
        diff[l]+=d;diff[r]-=d;
    }
    out.finish();vector<long long>tails;long long add=0;
    for(int i=0;i<n;i++){
        add+=diff[i];long long v=a[i]+add;auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end())tails.push_back(v);else *it=v;
    }
    int len=tails.size();need(claim==len);double low=100.0*len/n;
    return low<=60?low:min(100.0,60+log(len/(0.6*n)));
});}
