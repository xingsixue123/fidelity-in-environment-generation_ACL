#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2]);int n=in.integer(1,1000);vector<int> p(n);for(int& v:p)v=in.integer(1,n);
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;i++){int l=out.integer(1,n)-1,r=out.integer(1,n),d=out.integer(0,1);require(r-l==x);if(d==0)rotate(p.begin()+l,p.begin()+l+1,p.begin()+r);else rotate(p.begin()+l,p.begin()+r-1,p.begin()+r);}
    out.end();for(int i=0;i<n;i++)require(p[i]==i+1);return minimize_score(m,23.L*n,60.L*(230.L*n-m)/(207.L*n));
});}
