#include "common.hpp"
ld check(Reader& in,Reader& out,const char* ref) {
    int n=in.integer(2,10000),m=in.integer(1,500000),k=0;
    vector<char> a(n+1);
    for(int i=1;i<=n;++i) { a[i]=out.integer(0,1); k+=a[i]; }
    out.end();
    for(int i=0;i<m;++i) { int u=in.integer(1,n),v=in.integer(1,n); need(!(a[u]&&a[v])); }
    Reader r(ref); ll R=r.integer(1,n); r.end(); return maximize(k,R);
}
