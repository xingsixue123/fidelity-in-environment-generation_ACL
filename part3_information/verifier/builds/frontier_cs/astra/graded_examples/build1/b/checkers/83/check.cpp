#include "common.hpp"
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]),ref(p[3]);int n=in.bounded(1,1000000);double R=ref.real();require(R>0);vector<int8_t> f(n+1);int sum=0,M=0;
 for(int i=1;i<=n;i++){int v=out.bounded(-1,1);require(v!=0);f[i]=v;sum+=v;M=max(M,abs(sum));}out.end();require(f[1]==1);
 vector<int>spf(n+1);for(int i=2;i<=n;i++){if(!spf[i]){spf[i]=i;if(1LL*i*i<=n)for(int j=i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;}require(f[i]==f[spf[i]]*f[i/spf[i]]);}
 return M>=R?60*R/M:upper(R/M);
 });}
