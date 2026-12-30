#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]);int n=in.bounded(2,100);vector<long long>a(n),b(n);for(auto &v:a)v=in.integer();for(auto &v:b)v=in.integer();
 bool possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
 if(n==2)possible=(a==b)||(a[1]-1==b[0]&&a[0]+1==b[1]);
 string answer=out.token();if(answer=="No"){out.end();return possible?0.0:100.0;}require(answer=="Yes"&&possible);
 long long m=out.integer();require(m>=0);Reader ref(p[3]);long long standard=ref.integer();require(standard>=0);
 // No sequence of length >= 2*standard can earn points; avoid processing unbounded output.
 if(m>0&&(standard==0||m>=2*standard))return 0.0;
 require(m<=10000000);
 for(long long k=0;k<m;k++){int i=out.bounded(1,n)-1,j=out.bounded(i+2,n)-1;long long v=a[i];a[i]=a[j]-1;a[j]=v+1;}
 out.end();require(a==b);if(m==0)return 100.0;double low=60*max(0.0,(2.0*standard-m)/standard);return low<=60?low:upper((double)standard/m);
 });}
