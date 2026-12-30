#include "common.hpp"
long double solve(char** av) {
    Tokens in(av[1],1<<20),out(av[2],16<<20);
    int n=in.integer(1,1000); vector<int> a(n); for(int& x:a)x=in.integer(1,n);
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;++i) {
        int l=out.integer(1,n)-1,r=out.integer(1,n)-1,d=out.integer(0,1); need(r-l+1==x);
        if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);
        else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);
    }
    for(int i=0;i<n;++i)need(a[i]==i+1);
    out.finish(); in.finish(); return minimize_score(m,23.L*n,60*max(0.L,(230.L*n-m)/(207*n)));
}
int main(int c,char** v){return run_checker(c,v,solve);}
