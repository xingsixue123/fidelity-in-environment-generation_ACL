#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);
 if(!in.ok||n<1)return finish(0);vector<int>a(n);
 for(int &x:a){x=rd(in);if(!in.ok)return finish(0);}
 int m=rd(in);if(!in.ok||m<0)return finish(0);vector<pair<int,int>> j(m);
 for(auto &p:j){p.first=rd(in);p.second=rd(in);if(!in.ok)return finish(0);}
 long long r=rd(out);if(!out.ok||r<0||r>m)return finish(0);
 long long cost=0;
 for(int i=0;i<r;++i){
  long long u=rd(out),v=rd(out);if(!out.ok||u<0||u>=n||v<0||v>=n)return finish(0);
  swap(a[j[i].first],a[j[i].second]);swap(a[u],a[v]);cost+=llabs(u-v);
 }
 long long claim=rd(out);
 if(!out.ok||!out.end()||claim!=r*cost)return finish(0);
 for(int i=0;i<n;++i)if(a[i]!=i)return finish(0);
 double V=claim,B=3.3e15,H=1e13;
 if(V==0)return finish(100);
 double low=60*max(0.0,(B-V)/(B-H));
 return finish(low<=60?low:min(100.0,60+log(H/V)));
}
