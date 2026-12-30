#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]),out(a[2]);int T=in.integer(1,10000);double sum=0;
    for(int t=0;t<T;t++){
        int n=in.integer(1,40),m=in.integer(0,n*(n-1)/2);
        bool want[41][41]={},seen[41][41]={};bool used[41]={};
        for(int i=0;i<m;i++){int u=in.integer(1,n),v=in.integer(1,n);want[u][v]=want[v][u]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;i++)require(out.integer(1,240)==k);
        vector<int> g(k*k);for(int& v:g){v=out.integer(1,n);used[v]=true;}
        for(int r=0;r<k;r++)for(int c=0;c<k;c++){
            int u=g[r*k+c];
            for(int v:{r?g[(r-1)*k+c]:u,c?g[r*k+c-1]:u})if(u!=v){require(want[u][v]);seen[u][v]=seen[v][u]=true;}
        }
        for(int u=1;u<=n;u++){require(used[u]);for(int v=1;v<=n;v++)require(want[u][v]==seen[u][v]);}
        sum+=minimizing(k,1.5*n,60*max(0.0,(6-double(k)/n)/4.5));
    }
    in.end();out.end();return sum/T;
});}
