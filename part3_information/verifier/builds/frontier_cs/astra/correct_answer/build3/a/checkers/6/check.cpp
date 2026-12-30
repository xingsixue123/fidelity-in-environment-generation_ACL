#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2]);int t=in.integer(1,100000);long double total=0;
    for(int z=0;z<t;z++){
        int n=in.integer(1,40),m=in.integer(0,780);bool need[41][41]={},seen[41][41]={},color[41]={};
        for(int j=0;j<m;j++){int u=in.integer(1,n),v=in.integer(1,n);need[u][v]=need[v][u]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;i++)require(out.integer(1,240)==k);
        vector<int> prev(k),row(k);
        auto edge=[&](int u,int v){if(u!=v){require(need[u][v]);seen[u][v]=seen[v][u]=true;}};
        for(int r=0;r<k;r++){for(int c=0;c<k;c++){int v=out.integer(1,n);row[c]=v;color[v]=true;if(c)edge(row[c-1],v);if(r)edge(prev[c],v);}swap(prev,row);}
        for(int i=1;i<=n;i++){require(color[i]);for(int j=1;j<=n;j++)require(need[i][j]==seen[i][j]);}
        total+=minimize_score(k,1.5L*n,60*max(0.L,(6-(long double)k/n)/4.5L));
    }
    out.end();return total/t;
});}
