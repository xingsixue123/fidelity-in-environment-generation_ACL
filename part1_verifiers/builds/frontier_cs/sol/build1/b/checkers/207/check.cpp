#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;if(!(in>>n)||n<1||n>200000)reject();
 vector<int>a(n);for(auto &v:a)if(!(in>>v))reject();int m;if(!(in>>m)||m<0||m>600000)reject();
 Scan o(argv[2]);long long R=o.integer();if(R<0||R>m)reject();
 long long dist=0;
 for(int k=0;k<R;k++){
  int x,y;if(!(in>>x>>y)||x<0||x>=n||y<0||y>=n)reject();swap(a[x],a[y]);
  long long u=o.integer(),v=o.integer();if(u<0||u>=n||v<0||v>=n)reject();
  swap(a[u],a[v]);dist+=llabs(u-v);
 }
 long long claimed=o.integer();o.finish();
 if(claimed!=R*dist)reject();for(int i=0;i<n;i++)if(a[i]!=i)reject();
 if(claimed==0){award(100);return 0;}
 Scan ref(argv[3],1024);double B=ref.real(),H=ref.real();ref.finish();
 if(H<=0||B<=H)reject();double low=60*max(0.0,(B-claimed)/(B-H));
 award(low<=60?low:min(100.0,60+log(H/claimed)));
}
