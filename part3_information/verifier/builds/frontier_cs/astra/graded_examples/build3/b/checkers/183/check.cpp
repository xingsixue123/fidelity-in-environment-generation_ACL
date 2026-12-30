#include "common.hpp"

double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(2,10000),m=in.bounded(1,500000),k=0;vector<int>a(n);
    for(int& v:a){v=out.bounded(0,1);k+=v;}out.eof();
    for(int i=0;i<m;i++){int u=in.bounded(1,n)-1,v=in.bounded(1,n)-1;require(!(a[u]&&a[v]));}
    return maximize(k,ref.real());
}
