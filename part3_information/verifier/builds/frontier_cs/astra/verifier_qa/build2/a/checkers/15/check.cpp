#include "common.hpp"
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op);int n=in.integer(3,1000);vector<int>a(n),target(n);
    for(int &x:a)x=in.integer(1,n);
    if(n==3){target=a;if(target[0]>target[2])swap(target[0],target[2]);}
    else iota(target.begin(),target.end(),1);
    int m=out.integer(0,4*n);
    for(int i=0;i<m;++i){int x=out.integer(1,n-2),y=out.integer(1,n-2);require(x+y<n);
        vector<int>b;b.reserve(n);b.insert(b.end(),a.end()-y,a.end());b.insert(b.end(),a.begin()+x,a.end()-y);b.insert(b.end(),a.begin(),a.begin()+x);a.swap(b);
    }
    out.end();require(a==target);return minimize_score(m,2*n+1,60.0*(4*n-m)/(2*n-1));
}
