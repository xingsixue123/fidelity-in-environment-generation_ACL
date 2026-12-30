#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;if(!(in>>n)||n<1||n>1000000)reject();
 Scan o(argv[2]);vector<int8_t> f(n+1);long long pref=0,M=0;
 for(int i=1;i<=n;i++){long long v=o.integer();if(v!=1&&v!=-1)reject();f[i]=v;pref+=v;M=max(M,llabs(pref));}
 o.finish();if(f[1]!=1)reject();
 vector<int> spf(n+1);for(int i=2;i<=n;i++)if(!spf[i]){
  spf[i]=i;if(1LL*i*i<=n)for(int j=i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;
 }
 for(int i=2;i<=n;i++)if(f[i]!=f[spf[i]]*f[i/spf[i]])reject();
 double R=refreal(argv[3]);if(R<=0)reject();double low=60*R/M;
 award(low<=60?low:min(100.0,60+log(R/M)));
}
