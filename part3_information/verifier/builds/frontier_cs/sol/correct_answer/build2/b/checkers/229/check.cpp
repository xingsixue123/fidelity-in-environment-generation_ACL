#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]);int n;long long x;
    if(!(in>>n>>x)){points(0);return 0;}
    vector<long long>a(n);for(auto&v:a)in>>v;
    Reader out(argv[2]);long long claimed;
    if(!out.integer(claimed)||claimed<1||claimed>n){points(0);return 0;}
    vector<long long>diff(n+1);
    for(int i=0;i<10;i++){long long l,r,d;if(!out.integer(l)||!out.integer(r)||!out.integer(d)||l<1||r>n||l>r||d< -x||d>x){points(0);return 0;}diff[l-1]+=d;diff[r]-=d;}
    if(!out.done()){points(0);return 0;}
    vector<long long>tails;tails.reserve(n);long long add=0;
    for(int i=0;i<n;i++){add+=diff[i];long long v=a[i]+add;auto it=lower_bound(tails.begin(),tails.end(),v);if(it==tails.end())tails.push_back(v);else *it=v;}
    int len=tails.size();if(claimed!=len){points(0);return 0;}
    points(maxscore(len,0.6*n,100.0*len/n));
}
