#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]);int n=in.bounded(1,100000),m=in.bounded(1,100000);require(1LL*n*m<=100000);
 int k=out.bounded(0,n*m),cols=min(n,m),rows=max(n,m);vector<vector<int>>a(rows);vector<unsigned char>seen(n*m),pairs(cols*cols);
 for(int i=0;i<k;i++){int r=out.bounded(1,n)-1,c=out.bounded(1,m)-1;require(!seen[r*m+c]);seen[r*m+c]=1;if(n<m)swap(r,c);a[r].push_back(c);}
 out.end();for(auto &row:a)for(size_t i=0;i<row.size();i++)for(size_t j=0;j<i;j++){int x=min(row[i],row[j]),y=max(row[i],row[j]);require(!pairs[x*cols+y]);pairs[x*cols+y]=1;}
 double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));double low=100.0*k/(1.5*U);return low<=60?low:upper(k/(0.9*U));
 });}
