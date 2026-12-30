#include "../common.hpp"
int main(int argc,char**argv){try{
    if(argc!=4)return report(0); Scan in(argv[1]),out(argv[2],1'000'000),ref(argv[3],100);
    int n=in.integer(),m=out.integer();
    int req=(int)floor(sqrt(n/2.0));
    int lim=1;while(lim<=n)lim*=2;
    if(m<req||m>n||1LL*m*(m-1)/2>=lim)return report(0);
    vector<char> taken(n+1,0); vector<int>a(m);
    for(int &x:a){x=out.integer();if(x<1||x>n||taken[x])return report(0);taken[x]=1;}
    out.end(); int R=ref.integer();ref.end();if(R<=0)return report(0);
    vector<char> used(lim,0);
    for(int i=0;i<m;i++)for(int j=0;j<i;j++){
        int z=a[i]^a[j];if(used[z])return report(0);used[z]=1;
    }
    return report(maxScore(m,R,60.0*m/R));
}catch(...){return report(0);}}
