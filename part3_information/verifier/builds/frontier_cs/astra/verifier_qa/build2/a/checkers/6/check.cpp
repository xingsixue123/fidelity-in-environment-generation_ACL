#include "common.hpp"
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op);
    int t=in.integer(1,1000); double total=0;
    for(int z=0;z<t;++z) {
        int n=in.integer(1,40),m=in.integer(0,780);
        bool want[41][41]{},seen[41][41]{},color[41]{};
        for(int j=0;j<m;++j){int a=in.integer(1,n),b=in.integer(1,n);want[a][b]=want[b][a]=true;}
        int k=out.integer(1,240);
        for(int i=0;i<k;++i)require(out.integer()==k);
        vector<int> g(k*k);
        for(int &v:g){v=out.integer(1,n);color[v]=true;}
        for(int i=0;i<k;++i)for(int j=0;j<k;++j){
            int a=g[i*k+j];
            for(int b:{i?g[(i-1)*k+j]:a,j?g[i*k+j-1]:a})if(a!=b){require(want[a][b]);seen[a][b]=seen[b][a]=true;}
        }
        for(int a=1;a<=n;++a){require(color[a]);for(int b=1;b<=n;++b)require(want[a][b]==seen[a][b]);}
        total+=minimize_score(k,1.5*n,60*max(0.0,(6.0-double(k)/n)/4.5));
    }
    out.end();return total/t;
}
