#include "common.h"
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2]);int n=in.integer(4,100000);vector<int> par(n+1),degree(n+1);for(int i=2;i<=n;i++){par[i]=in.integer(1,i-1);degree[i]++;degree[par[i]]++;}
 int k=out.integer(1,4*n);vector<array<int,4>> bag(k);vector<int> sizes(k),occ(n+1),internal(n+1);vector<uint64_t> covered;covered.reserve(6ull*k);
 auto key=[&](int u,int v){if(u>v)swap(u,v);return (uint64_t)u*(n+1)+v;};
 for(int i=0;i<k;i++){int c=out.integer(0,4);sizes[i]=c;for(int j=0;j<c;j++){int u=out.integer(1,n);for(int h=0;h<j;h++)require(bag[i][h]!=u);bag[i][j]=u;++occ[u];for(int h=0;h<j;h++)covered.push_back(key(u,bag[i][h]));}}
 DSU dsu(k);for(int i=1;i<k;i++){int u=out.integer(1,k)-1,v=out.integer(1,k)-1;require(dsu.join(u,v));for(int j=0;j<sizes[u];j++)for(int h=0;h<sizes[v];h++)if(bag[u][j]==bag[v][h])++internal[bag[u][j]];}
 out.end();for(int u=1;u<=n;u++)require(occ[u]>0&&internal[u]==occ[u]-1);
 sort(covered.begin(),covered.end());auto check=[&](int u,int v){require(binary_search(covered.begin(),covered.end(),key(u,v)));};
 for(int i=2;i<=n;i++)check(i,par[i]);vector<int> leaves;for(int i=1;i<=n;i++)if(degree[i]==1)leaves.push_back(i);for(size_t i=0;i<leaves.size();i++)check(leaves[i],leaves[(i+1)%leaves.size()]);
 return score_min(k,3.L*n,60*max(0.L,(5.L*n-k)/(2.L*n)));
 });}
