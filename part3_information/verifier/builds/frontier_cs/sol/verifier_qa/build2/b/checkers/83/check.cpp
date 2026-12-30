#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n;f>>n;Tokens t(argv[2]);
    vector<int8_t> a(n+1);long long v,sum=0,mx=0;
    for(int i=1;i<=n;i++){
        if(!t.integer(v)||(v!=1&&v!=-1)){points(0);return 0;}
        a[i]=v;sum+=v;mx=max(mx,llabs(sum));
    }
    if(!t.end()||a[1]!=1){points(0);return 0;}
    vector<int> spf(n+1);
    for(int i=2;i<=n;i++)if(!spf[i]){spf[i]=i;if((long long)i*i<=n)for(long long j=(long long)i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;}
    for(int i=2;i<=n;i++)if(a[i]!=a[spf[i]]*a[i/spf[i]]){points(0);return 0;}
    double low=420./mx;points(low<=60?low:min(100.,60+log(7./mx)));
}
