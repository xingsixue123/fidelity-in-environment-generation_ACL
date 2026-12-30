#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(2,10000),m=in.integer(1,500000),k=0;
    vector<int> selected(n+1);
    for(int i=1;i<=n;++i)k+=selected[i]=out.integer(0,1);
    out.finish();
    for(int i=0;i<m;++i) {int u=in.integer(1,n),v=in.integer(1,n);require(!selected[u] || !selected[v]);}
    Reader ref(path);int r=ref.integer(1,n);ref.finish();
    return max_score(k,r);
}); }
