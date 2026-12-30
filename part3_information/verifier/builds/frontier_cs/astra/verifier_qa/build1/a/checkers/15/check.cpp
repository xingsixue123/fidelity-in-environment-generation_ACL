#include "common.hpp"
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    Reader in(a[1]),out(a[2]);int n=in.integer(3,1000);vector<int> p(n);
    for(int &v:p)v=in.integer(1,n);
    vector<int> target=p;
    if(n==3){auto alt=p;swap(alt[0],alt[2]);target=min(p,alt);}else sort(target.begin(),target.end());
    int m=out.integer(0,4*n); vector<int> next;next.reserve(n);
    for(int i=0;i<m;++i){int x=out.integer(1,n),y=out.integer(1,n);require(x+y<n);next.clear();
        next.insert(next.end(),p.end()-y,p.end());next.insert(next.end(),p.begin()+x,p.end()-y);next.insert(next.end(),p.begin(),p.begin()+x);p.swap(next);}
    require(out.end() && p==target);
    return minimizing(m,2*n+1,60*max(0.0,double(4*n-m)/(2*n-1)));
}); }
