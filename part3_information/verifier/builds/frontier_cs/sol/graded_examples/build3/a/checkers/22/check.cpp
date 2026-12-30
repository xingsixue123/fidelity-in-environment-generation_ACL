#include <bits/stdc++.h>
using namespace std;
struct DSU{vector<int> p,s;DSU(int n):p(n+1),s(n+1,1){iota(p.begin(),p.end(),0);}int get(int x){while(x!=p[x])x=p[x]=p[p[x]];return x;}bool join(int a,int b){a=get(a);b=get(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
int main(int argc,char**argv){double ans=0;try{
 if(argc<4||filesystem::file_size(argv[2])>20000000)throw 1;ifstream in(argv[1]),out(argv[2]);int n;if(!(in>>n)||n<4||n>100000)throw 1;
 vector<int> par(n+1),deg(n+1);for(int i=2;i<=n;i++){if(!(in>>par[i]))throw 1;deg[i]++;deg[par[i]]++;}
 vector<int> leaves;for(int i=1;i<=n;i++)if(deg[i]==1)leaves.push_back(i);
 int K;if(!(out>>K)||K<1||K>4*n)throw 1;
 vector<array<int,4>> bag(K+1);vector<unsigned char> sz(K+1);vector<int> count(n+1),links(n+1);
 unordered_set<unsigned long long> covered;covered.reserve(10*K);auto key=[](int a,int b){if(a>b)swap(a,b);return (unsigned long long)a<<32|(unsigned)b;};
 for(int i=1;i<=K;i++){int q;if(!(out>>q)||q<0||q>4)throw 1;sz[i]=q;for(int j=0;j<q;j++){int v;if(!(out>>v)||v<1||v>n)throw 1;for(int t=0;t<j;t++)if(bag[i][t]==v)throw 1;bag[i][j]=v;count[v]++;}for(int a=0;a<q;a++)for(int b=a+1;b<q;b++)covered.insert(key(bag[i][a],bag[i][b]));}
 DSU d(K);for(int i=1;i<K;i++){int a,b;if(!(out>>a>>b)||a<1||b<1||a>K||b>K||!d.join(a,b))throw 1;for(int u=0;u<sz[a];u++)for(int v=0;v<sz[b];v++)if(bag[a][u]==bag[b][v])links[bag[a][u]]++;}
 string extra;if(out>>extra)throw 1;
 for(int i=1;i<=n;i++)if(count[i]==0||links[i]!=count[i]-1)throw 1;
 for(int i=2;i<=n;i++)if(!covered.count(key(i,par[i])))throw 1;
 for(int i=0;i<(int)leaves.size();i++)if(!covered.count(key(leaves[i],leaves[(i+1)%leaves.size()])))throw 1;
 double L=60.0*max(0.0,(5.0*n-K)/(2.0*n));ans=L<=60?L:min(100.0,60+log(3.0*n/K));
 }catch(...){ans=0;}cout<<setprecision(12)<<"POINTS "<<ans<<'\n';}
