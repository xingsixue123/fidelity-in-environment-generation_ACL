#include "common.hpp"
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2]);int n=in.integer(3,1000);vector<int>a(n),target(n);for(int&i:a)i=in.integer(1,n);
    iota(target.begin(),target.end(),1);if(n==3){target=a;if(target[0]>target[2])swap(target[0],target[2]);}
    int m=out.integer(0,4*n);for(int i=0;i<m;i++){int x=out.integer(1,n),y=out.integer(1,n);need(x+y<n);vector<int>b;
        b.insert(b.end(),a.end()-y,a.end());b.insert(b.end(),a.begin()+x,a.end()-y);b.insert(b.end(),a.begin(),a.begin()+x);a.swap(b);}
    out.end();need(a==target);return minimize_score(m,2.L*n+1,60*max(0.L,(4.L*n-m)/(2*n-1)));
});}
