#include "common.h"
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2]);int n=in.integer(3,1000);vector<int> p(n),target(n);for(int &v:p)v=in.integer(1,n);
 iota(target.begin(),target.end(),1);if(n==3){target=p;if(target[0]>target[2])swap(target[0],target[2]);}
 int m=out.integer(0,4*n);for(int i=0;i<m;i++){int x=out.integer(1,n-2),y=out.integer(1,n-x-1);vector<int> q;q.reserve(n);q.insert(q.end(),p.end()-y,p.end());q.insert(q.end(),p.begin()+x,p.end()-y);q.insert(q.end(),p.begin(),p.begin()+x);p.swap(q);}
 out.end();require(p==target);return score_min(m,2*n+1,60*max(0.L,(4.L*n-m)/(2*n-1)));
 });}
