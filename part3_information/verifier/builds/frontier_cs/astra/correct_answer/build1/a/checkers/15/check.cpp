#include "common.hpp"
long double solve(char** av) {
    Tokens in(av[1],1<<20),out(av[2],1<<20);
    int n=in.integer(3,1000); vector<int> p(n),target(n),tmp;
    for(int& x:p)x=in.integer(1,n);
    iota(target.begin(),target.end(),1);
    if(n==3) {target=p; swap(p[0],p[2]); target=min(target,p); swap(p[0],p[2]);}
    int m=out.integer(0,4*n); tmp.reserve(n);
    for(int i=0;i<m;++i) {
        int x=out.integer(1,n-2),y=out.integer(1,n-2); need(x+y<n);
        tmp.clear(); tmp.insert(tmp.end(),p.end()-y,p.end()); tmp.insert(tmp.end(),p.begin()+x,p.end()-y); tmp.insert(tmp.end(),p.begin(),p.begin()+x); p.swap(tmp);
    }
    need(p==target); out.finish(); in.finish();
    return minimize_score(m,2*n+1,60*max(0.L,(4.L*n-m)/(2*n-1)));
}
int main(int c,char** v){return run_checker(c,v,solve);}
