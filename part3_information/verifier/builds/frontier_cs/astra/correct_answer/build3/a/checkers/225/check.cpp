#include "common.h"
struct SetInfo{uint16_t lo,hi,left,right,count;};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);
    vector<SetInfo> s(cnt+1);
    for(int i=1;i<=n;i++){int v=in.integer(1,n);s[i]={(uint16_t)v,(uint16_t)v,(uint16_t)i,(uint16_t)i,1};}
    for(int i=n+1;i<=cnt;i++){
        int u=out.integer(1,i-1),v=out.integer(1,i-1);auto A=s[u],B=s[v];require(A.hi<B.lo);
        s[i]={A.lo,B.hi,min(A.left,B.left),max(A.right,B.right),(uint16_t)(A.count+B.count)};
    }
    for(int i=0;i<q;i++){int l=in.integer(1,n),r=in.integer(l,n),k=out.integer(1,cnt);require(s[k].left==l&&s[k].right==r&&s[k].count==r-l+1);}
    out.end();return minimize_score(cnt,880000,100.L*(1-cnt/2200000.L));
});}
