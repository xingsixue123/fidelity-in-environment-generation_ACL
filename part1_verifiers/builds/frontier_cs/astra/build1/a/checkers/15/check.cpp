#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]),out(a[2]);int n=in.integer(3,1000);vector<int> p(n),target(n);
    for(int& x:p)x=in.integer(1,n);in.end();
    iota(target.begin(),target.end(),1);if(n==3){target=p;swap(target[0],target[2]);target=min(target,p);}
    int m=out.integer(0,4*n);for(int i=0;i<m;i++){
        int x=out.integer(1,n-2),y=out.integer(1,n-2);require(x+y<n);
        vector<int> q;q.reserve(n);q.insert(q.end(),p.end()-y,p.end());q.insert(q.end(),p.begin()+x,p.end()-y);q.insert(q.end(),p.begin(),p.begin()+x);p.swap(q);
    }
    out.end();require(p==target);return minimizing(m,2*n+1,60*max(0.0,double(4*n-m)/(2*n-1)));
});}
