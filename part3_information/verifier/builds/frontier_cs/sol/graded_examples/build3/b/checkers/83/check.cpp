#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n,R;if(!(in>>n)||!(ref>>R)||R<=0){points(0);return 0;}
 Tokens o(argv[2]);vector<int8_t> f(n+1);long long sum=0,M=0;
 for(int i=1;i<=n;i++){long long x;if(!o.integer(x)||(x!=-1&&x!=1)){points(0);return 0;}f[i]=x;sum+=x;M=max(M,llabs(sum));}
 if(!o.end()||f[1]!=1){points(0);return 0;}
 vector<int> spf(n+1);for(int i=2;i<=n;i++)if(!spf[i]){spf[i]=i;if(1LL*i*i<=n)for(int j=i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;}
 for(int i=2;i<=n;i++)if(f[i]!=f[spf[i]]*f[i/spf[i]]){points(0);return 0;}
 points(minscore(M,R,60.0*R/M));
}
