#include "common.hpp"
// Value separation makes every union disjoint. An interval of positions is
// identified exactly by its cardinality and minimum/maximum position.
struct SetInfo { uint16_t lo,hi,first,last,size; };
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    Reader in(a[1]),out(a[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);
    vector<SetInfo>s(cnt+1);
    for(int i=1;i<=n;++i){int v=in.integer(1,n);s[i]={(uint16_t)v,(uint16_t)v,(uint16_t)i,(uint16_t)i,1};}
    for(int i=n+1;i<=cnt;++i){int u=out.integer(1,i-1),v=out.integer(1,i-1);const auto &x=s[u],&y=s[v];require(x.hi<y.lo);
        s[i]={x.lo,y.hi,min(x.first,y.first),max(x.last,y.last),(uint16_t)(x.size+y.size)};}
    for(int i=0;i<q;++i){int l=in.integer(1,n),r=in.integer(l,n),id=out.integer(1,cnt);const auto &x=s[id];require(x.first==l && x.last==r && x.size==r-l+1);}
    require(out.end());return minimizing(cnt,880000,100*(1-double(cnt)/2200000));
}); }
