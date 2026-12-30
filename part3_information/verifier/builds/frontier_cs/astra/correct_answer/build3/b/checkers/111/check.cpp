#include "common.hpp"
ld check(Reader& in,Reader& out,const char* ref) {
    int n=in.integer(1,10000000), lim=1; while(lim<=n) lim*=2;
    int m=out.integer(0,n),minimum=sqrt(n/2);
    need(m>=minimum && 1LL*m*(m-1)/2<=lim-1);
    vector<int> a(m); vector<char> selected(n+1),seen(lim);
    for(int& x:a) { x=out.integer(1,n); need(!selected[x]); selected[x]=1; }
    out.end();
    for(int i=0;i<m;++i) for(int j=0;j<i;++j) {
        int x=a[i]^a[j]; need(!seen[x]); seen[x]=1;
    }
    Reader r(ref); ll R=r.integer(1,n); r.end(); return maximize(m,R);
}
