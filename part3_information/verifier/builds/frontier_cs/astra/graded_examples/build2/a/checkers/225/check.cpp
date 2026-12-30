#include "common.h"
// Strict value ordering makes child sets disjoint. Position extrema and cardinality
// therefore certify equality to any requested contiguous interval, without hashing.
struct Node{int lo,hi,first,last,size;};
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);vector<Node> s(cnt+1);
 for(int i=1;i<=n;i++){int v=in.integer(1,n);s[i]={v,v,i,i,1};}vector<pair<int,int>> queries(q);for(auto &p:queries){p.first=in.integer(1,n);p.second=in.integer(p.first,n);}
 for(int i=n+1;i<=cnt;i++){int u=out.integer(1,i-1),v=out.integer(1,i-1);const auto &A=s[u];const auto &B=s[v];require(A.hi<B.lo);s[i]={A.lo,B.hi,min(A.first,B.first),max(A.last,B.last),A.size+B.size};}
 for(auto [l,r]:queries){const auto &v=s[out.integer(1,cnt)];require(v.first==l&&v.last==r&&v.size==r-l+1);}out.end();return score_min(cnt,880000,100*(1-cnt/2200000.L));
 });}
