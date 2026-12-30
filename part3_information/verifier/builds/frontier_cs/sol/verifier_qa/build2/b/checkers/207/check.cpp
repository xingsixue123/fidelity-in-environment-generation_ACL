#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n,m;f>>n;vector<int>a(n);for(int &x:a)f>>x;f>>m;Tokens t(argv[2]);long long R;
    if(!t.integer(R)||R<0||R>m){points(0);return 0;}
    long long dist=0;
    for(int k=0,u,v,x,y;k<R;k++){
        if(!(f>>x>>y)){points(0);return 0;}
        swap(a[x],a[y]);long long p,q;
        if(!t.integer(p)||!t.integer(q)||p<0||q<0||p>=n||q>=n){points(0);return 0;}
        u=p;v=q;swap(a[u],a[v]);dist+=llabs(p-q);
    }
    long long printed;if(!t.integer(printed)||!t.end()){points(0);return 0;}
    __int128 real=(__int128)R*dist;
    if(real!=printed){points(0);return 0;}
    for(int i=0;i<n;i++)if(a[i]!=i){points(0);return 0;}
    if(real==0){points(100);return 0;}
    double V=(double)real,low=60*max(0.,(3.3e15-V)/(3.3e15-1e13));
    points(low<=60?low:min(100.,60+log(1e13/V)));
}
