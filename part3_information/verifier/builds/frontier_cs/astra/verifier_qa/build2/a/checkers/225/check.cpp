#include "common.hpp"
struct Node {int low,high,left,right,size;};
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);
    vector<Node>s(cnt+1);
    for(int i=1;i<=n;++i){int v=in.integer(1,n);s[i]={v,v,i,i,1};}
    for(int i=n+1;i<=cnt;++i){int u=out.integer(1,i-1),v=out.integer(1,i-1);const auto &a=s[u],&b=s[v];require(a.high<b.low);
        s[i]={a.low,b.high,min(a.left,b.left),max(a.right,b.right),a.size+b.size};
    }
    for(int i=0;i<q;++i){int l=in.integer(1,n),r=in.integer(l,n),id=out.integer(1,cnt);auto a=s[id];require(a.left==l&&a.right==r&&a.size==r-l+1);}
    out.end();return minimize_score(cnt,880000,100*(1-cnt/2200000.0));
}
