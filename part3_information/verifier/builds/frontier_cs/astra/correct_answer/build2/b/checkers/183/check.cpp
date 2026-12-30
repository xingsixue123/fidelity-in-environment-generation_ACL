#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(2,10000),m=in.integer(1,500000),k=0;
        vector<char> selected(n+1);
        for(int i=1;i<=n;++i) { selected[i]=out.integer(0,1); k+=selected[i]; }
        out.finish();
        for(int i=0;i<m;++i) {
            int u=in.integer(1,n),v=in.integer(1,n);
            need(u!=v && !(selected[u] && selected[v]));
        }
        in.finish();
        Reader r(ref); need(r.integer()==n); ld R=r.integer(1,n); r.finish();
        return logarithmic(60*k/R,k/R);
    });
}
