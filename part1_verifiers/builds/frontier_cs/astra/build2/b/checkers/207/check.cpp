#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]),out(a[2]); int n=in.integer(1,200000);
        vector<int> s(n); for(int &x:s) x=in.integer(0,n-1);
        int m=in.integer(1,600000),r=out.integer(0,m);
        long long distance=0;
        for(int k=0;k<r;++k) {
            int x=in.integer(0,n-1),y=in.integer(0,n-1); swap(s[x],s[y]);
            int u=out.integer(0,n-1),v=out.integer(0,n-1); swap(s[u],s[v]);
            distance+=abs(u-v);
        }
        long long V=distance*r;
        require(out.integer(0,LLONG_MAX)==V); out.end();
        for(int i=0;i<n;++i) require(s[i]==i);
        if(V==0) return 100;
        Reader ref(a[3]); long long B=ref.integer(0,LLONG_MAX),H=ref.integer(0,B);
        if(B==H) {
            if(V>H || H==0) return 0;
            return V==H ? 60 : min(100.L,60+logl((long double)H/V));
        }
        long double low=60*max(0.L,((long double)B-V)/(B-H));
        if(low<=60) return low;
        require(H>0);return min(100.L,60+logl((long double)H/V));
    });
}
