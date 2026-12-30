#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n;long long x;in>>n>>x;vector<long long>a(n),d(n+1);for(auto&v:a)in>>v;Reader r(argv[2]);long long claimed;if(!r.integer(claimed))return finish(0);
 for(int i=0;i<10;i++){long long l,R,v;if(!r.integer(l)||!r.integer(R)||!r.integer(v)||l<1||l>R||R>n||llabs(v)>x)return finish(0);d[l-1]+=v;d[R]-=v;}if(!r.done())return finish(0);for(int i=0;i<n;i++){a[i]+=d[i];if(i+1<n)d[i+1]+=d[i];}vector<long long> lis;for(long long v:a){auto it=lower_bound(lis.begin(),lis.end(),v);if(it==lis.end())lis.push_back(v);else*it=v;}if(claimed!=(long long)lis.size())return finish(0);double low=100.0*claimed/n;return finish(maximize(claimed,.6*n,low));
} ENDGUARD
