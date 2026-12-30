#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n,R;
    if(!(in>>n)||!(ref>>R)||R<=0){points(0);return 0;}
    vector<int> spf(n+1);for(int i=2;i<=n;i++)if(!spf[i]){spf[i]=i;if(1LL*i*i<=n)for(long long j=1LL*i*i;j<=n;j+=i)if(!spf[j])spf[j]=i;}
    Reader out(argv[2]);vector<signed char> f(n+1);int sum=0,M=0;
    for(int i=1;i<=n;i++){long long v;if(!out.integer(v)||(v!=1&&v!= -1)|| (i==1&&v!=1) || (i>1&&spf[i]!=i&&v!=f[spf[i]]*f[i/spf[i]])){points(0);return 0;}f[i]=v;sum+=v;M=max(M,abs(sum));}
    if(!out.done()){points(0);return 0;}
    points(minscore(M,R,60.0*R/M));
}
