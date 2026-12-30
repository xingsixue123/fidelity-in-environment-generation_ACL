#include "common.hpp"
double solve(Reader& in,Reader& out,Reader& ref) {
    int n=in.integer(2,10000),m=in.integer(1,500000),k=0;
    vector<unsigned char> chosen(n+1);
    for(int i=1;i<=n;i++) { chosen[i]=out.integer(0,1); k+=chosen[i]; }
    out.end();
    for(int i=0;i<m;i++) {
        int a=in.integer(1,n),b=in.integer(1,n);
        require(!(chosen[a] && chosen[b]));
    }
    return maximize(k,ref.integer(1,n));
}
