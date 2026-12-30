#include "common.hpp"
struct SetInfo{uint16_t low,high,left,right,size;};
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int n=in.integer(1,4096),q=in.integer(1,65536);vector<int>a(n);for(int&v:a)v=in.integer(1,n);
    vector<pair<int,int>>queries(q);for(auto&[l,r]:queries){l=in.integer(1,n);r=in.integer(l,n);}
    int cnt=out.integer(n,2200000);vector<SetInfo>s(cnt+1);
    for(int i=1;i<=n;++i)s[i]={(uint16_t)a[i-1],(uint16_t)a[i-1],(uint16_t)i,(uint16_t)i,1};
    for(int i=n+1;i<=cnt;++i){int u=out.integer(1,i-1),v=out.integer(1,i-1);auto A=s[u],B=s[v];need(A.high<B.low);
        s[i]={A.low,B.high,min(A.left,B.left),max(A.right,B.right),(uint16_t)(A.size+B.size)};
    }
    // Value separation proves disjointness. Cardinality and index extrema then
    // certify an exact contiguous interval, without hashes or gigantic bitsets.
    for(auto[l,r]:queries){auto S=s[out.integer(1,cnt)];need(S.left==l&&S.right==r&&S.size==r-l+1);}
    need(out.end());return minimizing(cnt,880000,100.0*(1-double(cnt)/2200000));
});}
