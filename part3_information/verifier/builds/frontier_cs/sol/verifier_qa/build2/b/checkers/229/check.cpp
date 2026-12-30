#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n;long long x;f>>n>>x;vector<long long>a(n);for(auto &z:a)f>>z;
    Tokens t(argv[2]);long long claim;if(!t.integer(claim)||claim<1||claim>n){points(0);return 0;}
    vector<long long>diff(n+1);
    for(int i=0;i<10;i++){long long l,r,d;if(!t.integer(l)||!t.integer(r)||!t.integer(d)||l<1||r>n||l>r||d< -x||d>x){points(0);return 0;}diff[l-1]+=d;diff[r]-=d;}
    if(!t.end()){points(0);return 0;}
    vector<long long>tails;tails.reserve(n);long long add=0;
    for(int i=0;i<n;i++){add+=diff[i];long long v=a[i]+add;auto it=lower_bound(tails.begin(),tails.end(),v);if(it==tails.end())tails.push_back(v);else *it=v;}
    if(claim!=(long long)tails.size()){points(0);return 0;}
    double low=100.*claim/n;points(low<=60?low:min(100.,60+log(claim/(0.6*n))));
}
