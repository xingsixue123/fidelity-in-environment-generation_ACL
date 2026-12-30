#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n;in>>n;Reader r(argv[2]);vector<int> f(n+1),spf(n+1);long long sum=0,M=0;
 for(int i=1;i<=n;i++){long long x;if(!r.integer(x)||(x!=1&&x!=-1))return finish(0);f[i]=x;sum+=x;M=max(M,llabs(sum));}if(!r.done()||f[1]!=1)return finish(0);
 vector<int> primes;for(int i=2;i<=n;i++){if(!spf[i]){spf[i]=i;primes.push_back(i);}for(int p:primes){if(p>spf[i]||1LL*i*p>n)break;spf[i*p]=p;}if(f[i]!=f[i/spf[i]]*f[spf[i]])return finish(0);}
 ifstream ref(argv[3]);double R;ref>>R;if(!(R>0))return finish(0);return finish(minimize(M,R,60*R/M));
} ENDGUARD
