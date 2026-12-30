#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
 double P=0;
 try{
 if(argc<4||filesystem::file_size(argv[2])>16000000)throw 1;
 ifstream in(argv[1]),out(argv[2]),ref(argv[3]);int n;in>>n;
 double R;if(!(ref>>R)||R<=0)throw 1;
 vector<int> spf(n+1),f(n+1);vector<int> primes;
 for(int i=2;i<=n;i++){if(!spf[i])spf[i]=i,primes.push_back(i);for(int p:primes){if(p>spf[i]||1LL*p*i>n)break;spf[p*i]=p;}}
 long long s=0,M=0;
 for(int i=1;i<=n;i++){
  int x;if(!(out>>x)||abs(x)!=1)throw 1;
  if(i==1&&x!=1)throw 1;
  if(i>1&&i!=spf[i]&&x!=f[spf[i]]*f[i/spf[i]])throw 1;
  f[i]=x;s+=x;M=max(M,llabs(s));
 }
 string extra;if(out>>extra)throw 1;
 double low=60*R/M;P=low<=60?low:min(100.0,60+log(R/M));
 }catch(...){P=0;}
 cout<<setprecision(15)<<"POINTS "<<clamp(P,0.0,100.0)<<'\n';
}
