#include "common.h"
// Strict value separation makes each union disjoint. A query is therefore
// exact iff its position extrema and cardinality describe the requested range.
struct Node{int low,high,left,right,size;};
int main(int argc,char**argv){return finish([&](){need(argc==4);Reader in(argv[1]),out(argv[2]);int n=in.integer(1,4096),q=in.integer(1,65536);int cnt=out.integer(n,2200000);vector<Node>a(cnt+1);for(int i=1;i<=n;i++){int v=in.integer(1,n);a[i]={v,v,i,i,1};}vector<pair<int,int>>queries(q);for(auto &p:queries){p.first=in.integer(1,n);p.second=in.integer(p.first,n);}for(int i=n+1;i<=cnt;i++){int u=out.integer(1,i-1),v=out.integer(1,i-1);need(a[u].high<a[v].low);a[i]={a[u].low,a[v].high,min(a[u].left,a[v].left),max(a[u].right,a[v].right),a[u].size+a[v].size};need(a[i].size<=n);}for(auto [l,r]:queries){int k=out.integer(1,cnt);need(a[k].left==l&&a[k].right==r&&a[k].size==r-l+1);}out.end();return minimize_score(cnt,880000,100*(1-cnt/2200000.0));});}
