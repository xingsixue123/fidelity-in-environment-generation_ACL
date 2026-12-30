#include "common.hpp"
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op);int n=in.integer(1,1000);vector<int>a(n);for(int &v:a)v=in.integer(1,n);
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;++i){int l=out.integer(1,n)-1,r=out.integer(1,n)-1,d=out.integer(0,1);require(r-l+1==x);
        if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);
    }
    out.end();for(int i=0;i<n;++i)require(a[i]==i+1);
    return minimize_score(m,23.0*n,60.0*(230.0*n-m)/(207.0*n));
}
