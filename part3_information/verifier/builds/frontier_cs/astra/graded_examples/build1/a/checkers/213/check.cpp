#include "common.hpp"
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2]);int n=in.integer(1,1000);vector<int>a(n);for(int &v:a)v=in.integer(1,n);
    int x=out.integer(1,n),m=out.integer(0,230*n);
    for(int i=0;i<m;i++){int l=out.integer(1,n)-1,r=out.integer(1,n),d=out.integer(0,1);require(r-l==x);if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r);else rotate(a.begin()+l,a.begin()+r-1,a.begin()+r);}
    out.end();for(int i=0;i<n;i++)require(a[i]==i+1);return minimizing(m,23*n,60*max(0.0,double(230*n-m)/(207*n)));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
