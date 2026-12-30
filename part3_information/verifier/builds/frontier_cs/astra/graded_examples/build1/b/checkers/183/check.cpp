#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]),ref(p[3]);int n=in.bounded(2,10000),m=in.bounded(1,500000);double R=ref.real();require(R>0);vector<int>a(n);int K=0;
 for(int &v:a){v=out.bounded(0,1);K+=v;}out.end();for(int i=0;i<m;i++){int u=in.bounded(1,n)-1,v=in.bounded(1,n)-1;require(!(a[u]&&a[v]));}return maximize(K,R);
 });}
