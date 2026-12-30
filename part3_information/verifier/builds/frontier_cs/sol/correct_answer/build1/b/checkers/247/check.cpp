#include "../common.hpp"
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],64'000'000),ref(argv[3],100);
    int n=in.integer();vector<long long>a(n),b(n);long long sa=0,sb=0;
    for(auto &v:a){v=in.integer();sa+=v;}for(auto &v:b){v=in.integer();sb+=v;}
    string v(out.token());long long mstd=ref.integer();ref.end();
    bool possible=sa==sb;
    if(n==2&&possible){vector<long long>c={a[1]-1,a[0]+1};possible=(a==b||c==b);}
    if(v=="No"){out.end();return report(possible?0:100);}
    if(v!="Yes"||!possible)return report(0);
    long long m=out.integer();if(m<0||m>8'000'000)return report(0);
    for(long long z=0;z<m;z++){int i=out.integer(),j=out.integer();if(i<1||j>n||i>=j)return report(0);--i;--j;
        long long u=a[i],w=a[j];a[i]=w-1;a[j]=u+1;}
    out.end();if(a!=b)return report(0);
    if(m==0)return report(100);if(mstd<=0)return report(0);
    double low=60.0*max(0.0,(2.0*mstd-m)/mstd);
    return report(minScore(m,mstd,low));
}catch(...){return report(0);}}
