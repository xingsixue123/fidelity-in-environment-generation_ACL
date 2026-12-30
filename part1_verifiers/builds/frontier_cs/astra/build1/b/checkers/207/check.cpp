#include "common.hpp"
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]);int n,m;need(bool(in>>n));vector<int>a(n);
    for(int &v:a)need(bool(in>>v));
    need(bool(in>>m));
    Reader out(argv[2]);int r=out.integer(0,m);long long cost=0;
    for(int k=0;k<r;k++){
        int x,y;need(bool(in>>x>>y));swap(a[x],a[y]);
        int u=out.integer(0,n-1),v=out.integer(0,n-1);swap(a[u],a[v]);cost+=abs(u-v);
    }
    long long V=1LL*r*cost;need(out.integer(0,LLONG_MAX)==V);out.finish();
    for(int i=0;i<n;i++)need(a[i]==i);
    if(V==0)return 100.0;
    Reader ref(argv[3]);double B=ref.real(),H=ref.real();need(B>=H&&H>=0);
    if(B==H)return H==0?0.0:min_score(V,H);
    double low=60*max(0.0,(B-V)/(B-H));
    if(low<=60)return low;
    need(H>0);return min(100.0,60+log(H/V));
});}
