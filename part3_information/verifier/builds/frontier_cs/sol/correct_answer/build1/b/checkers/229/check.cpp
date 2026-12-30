#include "../common.hpp"
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],1'000'000);
    int n=in.integer();long long x=in.integer();vector<long long>a(n),dif(n+1);
    for(auto &v:a)v=in.integer();int claim=out.integer();if(claim<1||claim>n)return report(0);
    for(int i=0;i<10;i++){int l=out.integer(),r=out.integer();long long d=out.integer();
        if(l<1||r>n||l>r||d< -x||d>x)return report(0);dif[l-1]+=d;dif[r]-=d;}
    out.end();vector<long long> tail;long long add=0;
    for(int i=0;i<n;i++){add+=dif[i];long long v=a[i]+add;
        auto p=lower_bound(tail.begin(),tail.end(),v);if(p==tail.end())tail.push_back(v);else *p=v;}
    if((int)tail.size()!=claim)return report(0);
    double low=100.0*claim/n;return report(maxScore(claim,0.6*n,low));
}catch(...){return report(0);}}
