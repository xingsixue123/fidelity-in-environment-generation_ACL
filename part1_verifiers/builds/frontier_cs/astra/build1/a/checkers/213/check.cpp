#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]),out(a[2]);int n=in.integer(1,1000);vector<int> p(n);for(int& x:p)x=in.integer(1,n);in.end();
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;i++){int l=out.integer(1,n)-1,r=out.integer(1,n)-1,d=out.integer(0,1);require(r-l+1==x);
        if(d==0)rotate(p.begin()+l,p.begin()+l+1,p.begin()+r+1);else rotate(p.begin()+l,p.begin()+r,p.begin()+r+1);}
    out.end();for(int i=0;i<n;i++)require(p[i]==i+1);
    return minimizing(m,23.0*n,60*max(0.0,double(230*n-m)/(207*n)));
});}
