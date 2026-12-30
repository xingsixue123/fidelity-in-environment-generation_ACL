#include "common.hpp"
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int t=in.integer(1,10000); double sum=0;
    for(int z=0;z<t;++z){
        int n=in.integer(1,40),m=in.integer(0,780); bool edge[41][41]={},seen[41][41]={},used[41]={};
        for(int i=0;i<m;++i){int a=in.integer(1,n),b=in.integer(1,n);edge[a][b]=edge[b][a]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;++i)need(out.integer(1,240)==k);
        vector<int> grid(k*k);
        for(int i=0;i<k*k;++i){int a=grid[i]=out.integer(1,n);used[a]=true;
            for(int j:{i%k?i-1:-1,i>=k?i-k:-1})if(j>=0&&a!=grid[j]){
                need(edge[a][grid[j]]);seen[a][grid[j]]=seen[grid[j]][a]=true;
            }
        }
        for(int a=1;a<=n;++a){need(used[a]);for(int b=a+1;b<=n;++b)need(edge[a][b]==seen[a][b]);}
        sum+=minimizing(k,1.5*n,60*max(0.0,(6.0-double(k)/n)/4.5));
    }
    need(out.end());return sum/t;
});}
