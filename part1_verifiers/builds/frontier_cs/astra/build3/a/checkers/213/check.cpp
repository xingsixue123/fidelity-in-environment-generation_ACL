#include "common.hpp"
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2]);int n=in.integer(1,1000);vector<int>a(n);for(int&i:a)i=in.integer(1,n);
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;i++){int l=out.integer(1,n)-1,r=out.integer(1,n)-1,d=out.integer(0,1);need(r-l+1==x);
        if(!d)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);}
    out.end();for(int i=0;i<n;i++)need(a[i]==i+1);return minimize_score(m,23.L*n,60*max(0.L,(230.L*n-m)/(207*n)));
});}
