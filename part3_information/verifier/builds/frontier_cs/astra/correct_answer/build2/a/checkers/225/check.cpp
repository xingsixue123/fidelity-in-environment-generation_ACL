#include "../common.hpp"
struct SetSummary {int lo,hi,left,right,size;};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);vector<SetSummary>s(cnt+1);
    for(int i=1;i<=n;++i){int v=in.integer(1,n);s[i]={v,v,i,i,1};}
    for(int i=n+1;i<=cnt;++i){int u=out.integer(1,i-1),v=out.integer(1,i-1);auto A=s[u],B=s[v];require(A.hi<B.lo);s[i]={A.lo,B.hi,min(A.left,B.left),max(A.right,B.right),A.size+B.size};}
    for(int i=0;i<q;++i){int l=in.integer(1,n),r=in.integer(l,n),id=out.integer(1,cnt);auto A=s[id];require(A.left==l&&A.right==r&&A.size==r-l+1);}
    out.end();return minimizing(cnt,880000,100*(1-cnt/2200000.0));
});}
