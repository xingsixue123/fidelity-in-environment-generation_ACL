#include "common.hpp"
struct SetSummary {int low,high,left,right,size;};
long double solve(char** av) {
    Tokens in(av[1],2<<20),out(av[2],64<<20);
    int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);
    vector<SetSummary> s(cnt+1);
    for(int i=1;i<=n;++i) {int a=in.integer(1,n); s[i]={a,a,i,i,1};}
    for(int i=n+1;i<=cnt;++i) {
        int u=out.integer(1,i-1),v=out.integer(1,i-1); const auto &a=s[u],&b=s[v];
        need(a.high<b.low);
        s[i]={a.low,b.high,min(a.left,b.left),max(a.right,b.right),a.size+b.size};
    }
    for(int i=0;i<q;++i) {
        int l=in.integer(1,n),r=in.integer(l,n),k=out.integer(1,cnt);
        need(s[k].left==l && s[k].right==r && s[k].size==r-l+1);
    }
    in.finish(); out.finish();
    return minimize_score(cnt,880000,100*(1-cnt/2200000.L));
}
int main(int c,char** v){return run_checker(c,v,solve);}
