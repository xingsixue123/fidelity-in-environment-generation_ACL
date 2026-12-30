#include "common.h"
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2]);int T=in.integer(1,100000);long double sum=0;
 for(int t=0;t<T;t++){
  int n=in.integer(1,40),m=in.integer(0,n*(n-1)/2);bool need[41][41]={},seen[41][41]={},used[41]={};
  for(int i=0;i<m;i++){int u=in.integer(1,n),v=in.integer(1,n);need[u][v]=need[v][u]=true;}
  int k=out.integer(1,240);for(int i=0;i<k;i++)require(out.integer(1,240)==k);
  vector<int> prev(k),row(k);for(int i=0;i<k;i++){for(int j=0;j<k;j++){int v=out.integer(1,n);row[j]=v;used[v]=true;
   auto edge=[&](int u){if(u!=v){require(need[u][v]);seen[u][v]=seen[v][u]=true;}};
   if(i)edge(prev[j]);if(j)edge(row[j-1]);}swap(prev,row);}
  for(int i=1;i<=n;i++){require(used[i]);for(int j=1;j<=n;j++)require(need[i][j]==seen[i][j]);}
  sum+=score_min(k,1.5L*n,60*max(0.L,(6-(long double)k/n)/4.5L));
 }
 out.end();return sum/T;
 });}
