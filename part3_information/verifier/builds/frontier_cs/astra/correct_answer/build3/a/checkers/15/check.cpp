#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2]);int n=in.integer(3,1000);vector<int> p(n),target(n),tmp;
    for(int& v:p)v=in.integer(1,n);
    iota(target.begin(),target.end(),1);
    if(n==3){target=p;swap(target[0],target[2]);target=min(target,p);}
    int m=out.integer(0,4*n);tmp.reserve(n);
    for(int i=0;i<m;i++){
        int x=out.integer(1,n-2),y=out.integer(1,n-2);require(x+y<n);
        tmp.clear();tmp.insert(tmp.end(),p.end()-y,p.end());tmp.insert(tmp.end(),p.begin()+x,p.end()-y);tmp.insert(tmp.end(),p.begin(),p.begin()+x);p.swap(tmp);
    }
    out.end();require(p==target);return minimize_score(m,2*n+1,60.L*(4*n-m)/(2*n-1));
});}
