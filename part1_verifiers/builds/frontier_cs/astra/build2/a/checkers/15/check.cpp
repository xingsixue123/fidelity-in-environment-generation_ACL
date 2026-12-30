#include "common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),out(a[2]);int n=in.integer(3,1000);vector<int>p(n);for(int&v:p)v=in.integer(1,n);in.end();
    vector<int> target(n);iota(target.begin(),target.end(),1);
    if(n==3){target=p;vector<int>q=p;swap(q[0],q[2]);target=min(target,q);}
    int m=out.integer(0,4*n);for(int i=0;i<m;++i){int x=out.integer(1,n-2),y=out.integer(1,n-2);require(x+y<n);vector<int>q;q.reserve(n);q.insert(q.end(),p.end()-y,p.end());q.insert(q.end(),p.begin()+x,p.end()-y);q.insert(q.end(),p.begin(),p.begin()+x);p.swap(q);}
    out.end();require(p==target);return minimize_score(m,2.L*n+1,60*max(0.L,(4.L*n-m)/(2.L*n-1)));
});}
