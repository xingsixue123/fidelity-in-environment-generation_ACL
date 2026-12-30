#include "common.hpp"
struct Summary{int lo,hi,left,right,size;};
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);vector<Summary>s(cnt+1);
    for(int i=1;i<=n;i++){int a=in.integer(1,n);s[i]={a,a,i,i,1};}
    vector<pair<int,int>>queries(q);for(auto&[l,r]:queries){l=in.integer(1,n);r=in.integer(l,n);}
    for(int i=n+1;i<=cnt;i++){int u=out.integer(1,i-1),v=out.integer(1,i-1);const auto&a=s[u];const auto&b=s[v];need(a.hi<b.lo);
        s[i]={a.lo,b.hi,min(a.left,b.left),max(a.right,b.right),a.size+b.size};}
    for(auto[l,r]:queries){int k=out.integer(1,cnt);need(s[k].left==l&&s[k].right==r&&s[k].size==r-l+1);}
    out.end();return minimize_score(cnt,880000,100*(1-cnt/2200000.L));
});}
