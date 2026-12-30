#include "common.hpp"
struct Info{uint16_t lo,hi,left,right,size;};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);vector<Info>s(cnt+1);
    for(int i=1;i<=n;++i){int v=in.integer(1,n);s[i]={(uint16_t)v,(uint16_t)v,(uint16_t)i,(uint16_t)i,1};}
    vector<pair<int,int>>queries(q);for(auto&[l,r]:queries){l=in.integer(1,n);r=in.integer(l,n);}in.end();
    for(int i=n+1;i<=cnt;++i){int u=out.integer(1,i-1),v=out.integer(1,i-1);require(s[u].hi<s[v].lo);s[i]={s[u].lo,s[v].hi,min(s[u].left,s[v].left),max(s[u].right,s[v].right),uint16_t(s[u].size+s[v].size)};}
    for(auto[l,r]:queries){int k=out.integer(1,cnt);require(s[k].left==l&&s[k].right==r&&s[k].size==r-l+1);}out.end();return minimize_score(cnt,880000,100*(1-cnt/2200000.L));
});}
