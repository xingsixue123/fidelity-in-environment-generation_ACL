#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
 double P=0;
 try{
 if(argc<4||filesystem::file_size(argv[2])>16000000)throw 1;
 ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
 long long B,H;if(!(ref>>B>>H)||B<=H||H<0)throw 1;
 int N,M;if(!(in>>N)||N<1||N>200000)throw 1;
 vector<int>a(N);for(int&i:a)if(!(in>>i))throw 1;
 if(!(in>>M)||M<0||M>600000)throw 1;
 int R;if(!(out>>R)||R<0||R>M)throw 1;
 long long sum=0;
 for(int k=0;k<M;k++){
  int x,y;if(!(in>>x>>y))throw 1;
  if(k<R){int u,v;if(!(out>>u>>v)||u<0||u>=N||v<0||v>=N)throw 1;
   swap(a[x],a[y]);swap(a[u],a[v]);sum+=llabs((long long)u-v);}
 }
 long long claimed;if(!(out>>claimed))throw 1;
 string extra;if(out>>extra)throw 1;
 for(int i=0;i<N;i++)if(a[i]!=i)throw 1;
 long long V=sum*R;if(claimed!=V)throw 1;
 if(V==0)P=100;
 else{
  double low=60*max(0.0,(double)(B-V)/(B-H));
  P=low<=60?low:(H>0?min(100.0,60+log((double)H/V)):0);
 }
 }catch(...){P=0;}
 cout<<setprecision(15)<<"POINTS "<<clamp(P,0.0,100.0)<<'\n';
}
