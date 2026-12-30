#include "../common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int T=in.integer(1,100000);double sum=0;
    for(int tc=0;tc<T;++tc){int n=in.integer(1,40),m=in.integer(0,n*(n-1)/2);bool want[41][41]={},got[41][41]={},seen[41]={};
        for(int j=0;j<m;++j){int u=in.integer(1,n),v=in.integer(1,n);want[u][v]=want[v][u]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;++i)require(out.integer(1,240)==k);
        vector<int>g(k*k);for(int&i:g){i=out.integer(1,n);seen[i]=true;}
        for(int r=0;r<k;++r)for(int c=0;c<k;++c){int u=g[r*k+c];if(r){int v=g[(r-1)*k+c];if(u!=v)got[u][v]=got[v][u]=true;}if(c){int v=g[r*k+c-1];if(u!=v)got[u][v]=got[v][u]=true;}}
        for(int u=1;u<=n;++u){require(seen[u]);for(int v=1;v<=n;++v)require(got[u][v]==want[u][v]);}
        sum+=minimizing(k,1.5*n,60*max(0.0,(6.0-double(k)/n)/4.5));
    }out.end();return sum/T;
});}
