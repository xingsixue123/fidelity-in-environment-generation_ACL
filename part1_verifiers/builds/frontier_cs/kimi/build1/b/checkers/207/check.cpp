#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n,m;in>>n;vector<int>a(n);for(int&x:a)in>>x;in>>m;vector<pair<int,int>> js(m);for(auto&[x,y]:js)in>>x>>y;Reader r(argv[2]);long long R;if(!r.integer(R)||R<0||R>m)return finish(0);long long sum=0;
 for(long long k=0;k<R;k++){swap(a[js[k].first],a[js[k].second]);long long x,y;if(!r.integer(x)||!r.integer(y)||x<0||x>=n||y<0||y>=n)return finish(0);swap(a[x],a[y]);sum+=llabs(x-y);}long long V;if(!r.integer(V)||V!=R*sum||!r.done())return finish(0);for(int i=0;i<n;i++)if(a[i]!=i)return finish(0);
 ifstream ref(argv[3]);double B,H;ref>>B>>H;if(!(B>0)||!(H>0)||H>B)return finish(0);if(V==0)return finish(100);double low=(B==H?0:60*max(0.0,(B-V)/(B-H)));return finish(minimize(V,H,low));
} ENDGUARD
