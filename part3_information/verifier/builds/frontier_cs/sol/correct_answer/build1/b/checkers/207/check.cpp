#include "../common.hpp"
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1]),out(argv[2],20'000'000),ref(argv[3],100);
    int n=in.integer();vector<int>a(n);for(auto &v:a)v=in.integer();int m=in.integer();
    int R=out.integer();if(R<0||R>m)return report(0);long long dist=0;
    for(int k=0;k<R;k++){
        int x=in.integer(),y=in.integer();if(x<0||x>=n||y<0||y>=n)return report(0);swap(a[x],a[y]);
        int u=out.integer(),v=out.integer();if(u<0||u>=n||v<0||v>=n)return report(0);
        swap(a[u],a[v]);dist+=llabs((long long)u-v);
    }
    long long claimed=out.integer();out.end();long long V=dist*R;
    if(claimed!=V)return report(0);
    for(int i=0;i<n;i++)if(a[i]!=i)return report(0);
    if(V==0)return report(100);
    double B=ref.real(),H=ref.real();ref.end();if(H<=0||B<=H)return report(0);
    double low=60*max(0.0,(B-V)/(B-H));return report(minScore(V,H,low));
}catch(...){return report(0);}}
