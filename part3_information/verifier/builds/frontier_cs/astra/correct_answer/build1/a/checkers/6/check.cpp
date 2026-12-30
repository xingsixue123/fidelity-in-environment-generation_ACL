#include "common.hpp"
long double solve(char** av) {
    Tokens in(av[1],1<<20),out(av[2],16<<20);
    int t=in.integer(1,1000); long double total=0;
    for(int z=0;z<t;++z) {
        int n=in.integer(1,40),m=in.integer(0,n*(n-1)/2);
        bool edge[41][41]={},seen[41][41]={},has[41]={};
        for(int i=0;i<m;++i) {int a=in.integer(1,n),b=in.integer(1,n); edge[a][b]=edge[b][a]=true;}
        int k=out.integer(1,240);
        for(int i=0;i<k;++i) need(out.integer(0,240)==k);
        vector<int> grid(k*k);
        for(int& x:grid) {x=out.integer(1,n); has[x]=true;}
        for(int i=0;i<k;++i) for(int j=0;j<k;++j) {
            int a=grid[i*k+j];
            for(int b: {i?grid[(i-1)*k+j]:a,j?grid[i*k+j-1]:a}) if(a!=b) {need(edge[a][b]); seen[a][b]=seen[b][a]=true;}
        }
        for(int a=1;a<=n;++a) {need(has[a]); for(int b=1;b<=n;++b)need(edge[a][b]==seen[a][b]);}
        total+=minimize_score(k,1.5L*n,60*max(0.L,(6-(long double)k/n)/4.5L));
    }
    in.finish(); out.finish(); return total/t;
}
int main(int c,char** v){return run_checker(c,v,solve);}
