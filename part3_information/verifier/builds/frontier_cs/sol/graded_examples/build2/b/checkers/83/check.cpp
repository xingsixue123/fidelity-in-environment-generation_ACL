#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
 double ans=0;
 try{
  if(argc!=4||filesystem::file_size(argv[2])>40000000)throw 1;
  ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
  int n,R;if(!(in>>n)||!(ref>>R)||n<1||R<=0)throw 1;
  vector<int> spf(n+1),f(n+1);vector<int> primes;
  for(int i=2;i<=n;i++){
   if(!spf[i])spf[i]=i,primes.push_back(i);
   for(int p:primes){if(p>spf[i]||1LL*i*p>n)break;spf[i*p]=p;}
  }
  long long sum=0,M=0;
  for(int i=1;i<=n;i++){
   int v;if(!(out>>v)||(v!=1&&v!=-1))throw 1;
   if(i==1){if(v!=1)throw 1;}
   else if(i!=spf[i]&&v!=f[spf[i]]*f[i/spf[i]])throw 1;
   f[i]=v;sum+=v;M=max(M,llabs(sum));
  }
  string extra;if(out>>extra)throw 1;
  ans=M>=R?60.0*R/M:min(100.0,60+log((double)R/M));
 }catch(...){ans=0;}
 cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(ans,0.0,100.0)<<'\n';
}
