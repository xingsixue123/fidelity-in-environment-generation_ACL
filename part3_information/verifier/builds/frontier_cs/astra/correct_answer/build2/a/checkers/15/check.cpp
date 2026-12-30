#include "../common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int n=in.integer(3,1000);vector<int>p(n),target(n);for(int&i:p)i=in.integer(1,n);
    iota(target.begin(),target.end(),1);if(n==3){target=p;swap(target[0],target[2]);target=min(target,p);}
    int m=out.integer(0,4*n);vector<int>q;q.reserve(n);
    for(int i=0;i<m;++i){int x=out.integer(1,n),y=out.integer(1,n);require(x+y<n);q.clear();q.insert(q.end(),p.end()-y,p.end());q.insert(q.end(),p.begin()+x,p.end()-y);q.insert(q.end(),p.begin(),p.begin()+x);p.swap(q);}
    out.end();require(p==target);return minimizing(m,2*n+1,60*max(0.0,double(4*n-m)/(2*n-1)));
});}
