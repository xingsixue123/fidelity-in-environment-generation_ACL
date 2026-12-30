#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
 double ans=0;
 try{
  if(argc!=4||filesystem::file_size(argv[2])>40000000)throw 1;
  ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
  long double B,H;if(!(ref>>B>>H)||!(B>H)||!(H>0))throw 1;
  int n,m;if(!(in>>n)||n<1||n>200000)throw 1;
  vector<int>a(n);
  for(int &x:a)if(!(in>>x)||x<0||x>=n)throw 1;
  if(!(in>>m)||m<0||m>600000)throw 1;
  vector<pair<int,int>> j(m);
  for(auto &[x,y]:j)if(!(in>>x>>y)||x<0||x>=n||y<0||y>=n)throw 1;
  int r;if(!(out>>r)||r<0||r>m)throw 1;
  long long sum=0;
  for(int k=0;k<r;k++){
   auto [x,y]=j[k];swap(a[x],a[y]);
   int u,v;if(!(out>>u>>v)||u<0||u>=n||v<0||v>=n)throw 1;
   swap(a[u],a[v]);sum+=abs(u-v);
  }
  long long claim;if(!(out>>claim))throw 1;
  string extra;if(out>>extra)throw 1;
  long long value=1LL*r*sum;
  if(claim!=value)throw 1;
  for(int i=0;i<n;i++)if(a[i]!=i)throw 1;
  if(value==0)ans=100;
  else{
   long double low=60*max((long double)0,(B-value)/(B-H));
   ans=low<=60?double(low):min(100.0,60+log(double(H/value)));
  }
 }catch(...){ans=0;}
 cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(ans,0.0,100.0)<<'\n';
}
