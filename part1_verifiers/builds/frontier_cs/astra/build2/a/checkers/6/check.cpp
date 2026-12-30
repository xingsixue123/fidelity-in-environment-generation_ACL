#include "common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]); int t=in.integer(1,100000);long double sum=0;
    for(int z=0;z<t;++z){int n=in.integer(1,40),m=in.integer(0,780);bool want[41][41]={},got[41][41]={};
        for(int i=0;i<m;++i){int u=in.integer(1,n),v=in.integer(1,n);want[u][v]=want[v][u]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;++i)require(out.integer(1,240)==k);
        vector<vector<int>> g(k,vector<int>(k));vector<bool>seen(n+1);
        for(int i=0;i<k;++i)for(int j=0;j<k;++j){int c=g[i][j]=out.integer(1,n);seen[c]=true;
            for(int v:{i?g[i-1][j]:c,j?g[i][j-1]:c})if(v!=c){require(want[c][v]);got[c][v]=got[v][c]=true;}}
        for(int u=1;u<=n;++u){require(seen[u]);for(int v=u+1;v<=n;++v)require(want[u][v]==got[u][v]);}
        sum+=minimize_score(k,1.5L*n,60*max(0.L,(6.L-(long double)k/n)/4.5L));
    }in.end();out.end();return sum/t;
});}
