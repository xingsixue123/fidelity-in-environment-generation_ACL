#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(1,200000); vector<int> a(n); vector<char> seen(n);
        for(auto &v:a) { v=in.integer(0,n-1); need(!seen[v]); seen[v]=1; }
        int m=in.integer(1,600000),rounds=out.integer(0,m); i64 sum=0;
        for(int k=0;k<m;++k) {
            int x=in.integer(0,n-1),y=in.integer(0,n-1);
            if(k<rounds) {
                swap(a[x],a[y]);
                int u=out.integer(0,n-1),v=out.integer(0,n-1);
                swap(a[u],a[v]); sum+=abs(u-v);
            }
        }
        in.finish(); i64 V=rounds*sum;
        need(out.integer(0,LLONG_MAX)==V); out.finish();
        for(int i=0;i<n;++i) need(a[i]==i);
        if(!V) return 100;
        Reader r(ref); need(r.integer()==n && r.integer()==m);
        i64 B=r.integer(0),H=r.integer(0,B); r.finish();
        if(B==H) {
            if(V>H || !H) return 0;
            return min((ld)100,60+logl((ld)H/V));
        }
        ld low=60*max((ld)0,((ld)B-V)/(B-H));
        return logarithmic(low,(ld)H/V);
    });
}
