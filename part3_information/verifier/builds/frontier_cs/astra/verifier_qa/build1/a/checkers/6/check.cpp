#include "common.hpp"
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    Reader in(a[1]),out(a[2]); int tests=in.integer(1,10000); double sum=0;
    for(int test=0;test<tests;++test) {
        int n=in.integer(1,40),m=in.integer(0,780); bool edge[41][41]={},seen[41][41]={},present[41]={};
        for(int i=0;i<m;++i) {int u=in.integer(1,n),v=in.integer(1,n);edge[u][v]=edge[v][u]=true;}
        int k=out.integer(1,240);
        for(int i=0;i<k;++i)require(out.integer()==k);
        vector<int> grid(k*k);
        for(int &v:grid){v=out.integer(1,n);present[v]=true;}
        for(int i=1;i<=n;++i)require(present[i]);
        auto adj=[&](int u,int v){if(u!=v){require(edge[u][v]);seen[u][v]=seen[v][u]=true;}};
        for(int r=0;r<k;++r)for(int c=0;c<k;++c){if(r)adj(grid[r*k+c],grid[(r-1)*k+c]);if(c)adj(grid[r*k+c],grid[r*k+c-1]);}
        for(int u=1;u<=n;++u)for(int v=u+1;v<=n;++v)require(edge[u][v]==seen[u][v]);
        sum+=minimizing(k,1.5*n,60*max(0.0,(6-double(k)/n)/4.5));
    }
    require(out.end());return sum/tests;
}); }
