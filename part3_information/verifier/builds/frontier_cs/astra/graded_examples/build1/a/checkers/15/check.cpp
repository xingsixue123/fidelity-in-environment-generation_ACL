#include "common.hpp"
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2]);int n=in.integer(3,1000);vector<int>a(n),target(n);
    for(int &v:a)v=in.integer(1,n);iota(target.begin(),target.end(),1);
    if(n==3){target=a;if(target[0]>target[2])swap(target[0],target[2]);}
    int m=out.integer(0,4*n);
    vector<int>b;b.reserve(n);
    for(int i=0;i<m;i++){
        int x=out.integer(1,n-2),y=out.integer(1,n-2);require(x+y<n);b.clear();
        b.insert(b.end(),a.end()-y,a.end());b.insert(b.end(),a.begin()+x,a.end()-y);b.insert(b.end(),a.begin(),a.begin()+x);a.swap(b);
    }
    out.end();require(a==target);return minimizing(m,2*n+1,60*max(0.0,double(4*n-m)/(2*n-1)));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
