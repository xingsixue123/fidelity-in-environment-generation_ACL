#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);
 if(!in.ok||n<1||n>1000000)return finish(0);
 vector<int> spf(n+1);for(int i=2;i<=n;++i)if(!spf[i]){spf[i]=i;if(1LL*i*i<=n)for(int j=i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;}
 vector<int8_t> f(n+1);long long sum=0,ma=0;
 for(int i=1;i<=n;++i){long long v=rd(out);if(!out.ok||(v!=1&&v!=-1))return finish(0);f[i]=v;if(i==1&&v!=1)return finish(0);if(i>1&&i!=spf[i]&&v!=f[spf[i]]*f[i/spf[i]])return finish(0);sum+=v;ma=max(ma,llabs(sum));}
 if(!out.end())return finish(0);return finish(min_score(ma,7));
}
