#include "../common.hpp"
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],5'000'000),ref(argv[3],100);
    int n=in.integer();vector<int> spf(n+1),f(n+1);
    for(int i=2;i<=n;i++)if(!spf[i]){spf[i]=i;if(1LL*i*i<=n)for(int j=i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;}
    long long sum=0,M=0;
    for(int i=1;i<=n;i++){int x=out.integer();if(x!=1&&x!=-1)return report(0);f[i]=x;
        if(i==1&&x!=1)return report(0);
        if(i>1&&spf[i]!=i&&x!=f[spf[i]]*f[i/spf[i]])return report(0);
        sum+=x;M=max(M,llabs(sum));
    }out.end();long long R=ref.integer();ref.end();if(R<=0)return report(0);
    return report(minScore(M,R,60.0*R/M));
}catch(...){return report(0);}}
