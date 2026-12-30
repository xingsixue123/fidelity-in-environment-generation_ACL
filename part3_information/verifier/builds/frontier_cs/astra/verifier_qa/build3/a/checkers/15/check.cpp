#include "common.hpp"
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int n=in.integer(3,1000);vector<int>a(n);for(int&v:a)v=in.integer(1,n);
    vector<int>target=a;
    if(n==3){if(target[0]>target[2])swap(target[0],target[2]);}
    else iota(target.begin(),target.end(),1);
    int m=out.integer(0,4*n);
    for(int i=0;i<m;++i){int x=out.integer(1,n-2),y=out.integer(1,n-2);need(x+y<n);
        vector<int>b;b.reserve(n);b.insert(b.end(),a.end()-y,a.end());b.insert(b.end(),a.begin()+x,a.end()-y);b.insert(b.end(),a.begin(),a.begin()+x);a.swap(b);
    }
    need(out.end()&&a==target);
    return minimizing(m,2*n+1,60.0*max(0,4*n-m)/(2*n-1));
});}
