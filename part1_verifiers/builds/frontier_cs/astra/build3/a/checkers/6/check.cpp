#include "common.hpp"
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2]);int t=in.integer(1,100000);long double total=0;
    for(int z=0;z<t;z++){
        int n=in.integer(1,40),m=in.integer(0,780);bool adj[41][41]={},seen[41][41]={},used[41]={};
        for(int i=0;i<m;i++){int a=in.integer(1,n),b=in.integer(1,n);adj[a][b]=adj[b][a]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;i++)need(out.integer(1,240)==k);
        vector<vector<int>> a(k,vector<int>(k));
        for(int i=0;i<k;i++)for(int j=0;j<k;j++){int c=a[i][j]=out.integer(1,n);used[c]=true;
            for(int d:{i?a[i-1][j]:c,j?a[i][j-1]:c})if(c!=d){need(adj[c][d]);seen[c][d]=seen[d][c]=true;}}
        for(int a=1;a<=n;a++){need(used[a]);for(int b=1;b<=n;b++)need(adj[a][b]==seen[a][b]);}
        total+=minimize_score(k,1.5L*n,60*max(0.L,(6-(long double)k/n)/4.5L));
    }out.end();return total/t;
});}
