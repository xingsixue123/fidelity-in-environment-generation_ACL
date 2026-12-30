#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]),ref(p[3]);int n=in.bounded(1,10000000);double R=ref.real();require(R>0);int m=out.bounded(0,n);int minimum=(int)sqrt(n/2);require(m>=minimum);
 unsigned bound=1;while(bound<=(unsigned)n)bound<<=1;require(1LL*m*(m-1)/2<=bound-1);
 vector<int>a(m);vector<uint64_t>seen((bound+63)/64),members((n+64)/64);
 for(int &v:a){v=out.bounded(1,n);uint64_t mask=1ULL<<(v&63);require(!(members[v>>6]&mask));members[v>>6]|=mask;}out.end();
 for(int i=0;i<m;i++)for(int j=0;j<i;j++){unsigned v=a[i]^a[j];uint64_t mask=1ULL<<(v&63);require(!(seen[v>>6]&mask));seen[v>>6]|=mask;}
 return maximize(m,R);
 });}
