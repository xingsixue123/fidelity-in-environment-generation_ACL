#include "fast.h"
int main(int argc,char**argv){
 if(argc!=4){result(0);return 0;}Scan in(argv[1]),out(argv[2]);long long v,w;if(!in.num(v)||!in.num(w)){result(0);return 0;}int n=v,q=w;
 if(n<1||n>4096||q<1||q>65536){result(0);return 0;}
 vector<int> val(n+1),pos(n+1);for(int i=1;i<=n;i++){if(!in.num(v)||v<1||v>n){result(0);return 0;}val[i]=v;pos[v]=i;}
 vector<pair<int,int>> req(q);for(auto &p:req){if(!in.num(v)||!in.num(w)||v<1||w>n||v>w){result(0);return 0;}p={(int)v,(int)w};}
 if(!out.num(v)||v<n||v>2200000){result(0);return 0;}int total=v;
 vector<int> mn(total+1),mx(total+1),lo(total+1),hi(total+1),sz(total+1);
 for(int i=1;i<=n;i++){mn[i]=mx[i]=val[i];lo[i]=hi[i]=i;sz[i]=1;}
 for(int i=n+1;i<=total;i++){
   if(!out.num(v)||!out.num(w)||v<1||w<1||v>=i||w>=i){result(0);return 0;}
   int a=v,b=w;if(mx[a]>=mn[b]){result(0);return 0;}
   mn[i]=mn[a];mx[i]=mx[b];lo[i]=min(lo[a],lo[b]);hi[i]=max(hi[a],hi[b]);sz[i]=sz[a]+sz[b];
 }
 for(auto [l,r]:req){if(!out.num(v)||v<1||v>total){result(0);return 0;}int i=v;if(sz[i]!=r-l+1||lo[i]<l||hi[i]>r){result(0);return 0;}}
 if(!out.end()){result(0);return 0;}
 double L=100*(1.-double(total)/2200000.);result(minscore(total,880000.,L));
}
