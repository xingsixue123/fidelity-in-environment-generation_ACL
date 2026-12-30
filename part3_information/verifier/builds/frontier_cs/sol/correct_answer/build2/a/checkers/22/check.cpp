#include "../common.hpp"
struct DSU{vector<int> p,s;DSU(int n):p(n+1),s(n+1,1){iota(p.begin(),p.end(),0);}int f(int x){return p[x]==x?x:p[x]=f(p[x]);}bool add(int a,int b){a=f(a);b=f(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],2000000),out(argv[2],30000000);int n,k;if(!in.num(n)||n<4||n>100000)throw 1;vector<int> par(n+1),child(n+1);for(int v=2;v<=n;v++){if(!in.num(par[v]))throw 1;child[par[v]]++;}if(!out.num(k)||k<1||k>4*n)throw 1;
 auto key=[](int a,int b)->uint64_t{if(a>b)swap(a,b);return ((uint64_t)a<<32)|(uint32_t)b;};
 unordered_set<uint64_t> needed;needed.reserve(3*n);for(int v=2;v<=n;v++)needed.insert(key(v,par[v]));vector<int> leaves;for(int v=2;v<=n;v++)if(!child[v])leaves.push_back(v);for(size_t i=0;i<leaves.size();i++)needed.insert(key(leaves[i],leaves[(i+1)%leaves.size()]));
 vector<array<int,4>> bag(k+1);vector<int> bs(k+1),occ(n+1),ed(n+1);for(int i=1;i<=k;i++){int sz;if(!out.num(sz)||sz<0||sz>4)throw 1;bs[i]=sz;for(int j=0;j<sz;j++){int v;if(!out.num(v)||v<1||v>n)throw 1;bag[i][j]=v;for(int z=0;z<j;z++)if(bag[i][z]==v)throw 1;occ[v]++;}for(int a=0;a<sz;a++)for(int b=0;b<a;b++)needed.erase(key(bag[i][a],bag[i][b]));}
 if(!needed.empty())throw 1;DSU d(k);for(int i=1,u,v;i<k;i++){if(!out.num(u)||!out.num(v)||u<1||v<1||u>k||v>k||!d.add(u,v))throw 1;for(int a=0;a<bs[u];a++)for(int b=0;b<bs[v];b++)if(bag[u][a]==bag[v][b])ed[bag[u][a]]++;}
 if(!out.end())throw 1;for(int v=1;v<=n;v++)if(!occ[v]||ed[v]!=occ[v]-1)throw 1;
 double low=60*max(0.0,(5.0*n-k)/(2.0*n));points(minimize(k,3.0*n,low));
 }catch(...){points(0);}}
