#include "common.hpp"
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int n=in.integer(1,1000);vector<int>a(n);for(int&v:a)v=in.integer(1,n);
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;++i){int l=out.integer(1,n)-1,r=out.integer(1,n)-1,d=out.integer(0,1);need(r-l+1==x);
        if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);
        else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);
    }
    need(out.end());for(int i=0;i<n;++i)need(a[i]==i+1);
    return minimizing(m,23*n,60.0*max(0,230*n-m)/(207*n));
});}
