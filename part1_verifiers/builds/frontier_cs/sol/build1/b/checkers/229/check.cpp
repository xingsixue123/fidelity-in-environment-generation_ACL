#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;long long x;if(!(in>>n>>x)||n<1||n>200000)reject();
 vector<long long> a(n+2),diff(n+3);for(int i=1;i<=n;i++)if(!(in>>a[i]))reject();
 Scan o(argv[2]);long long claim=o.integer();if(claim<1||claim>n)reject();
 for(int i=0;i<10;i++){long long l=o.integer(),r=o.integer(),d=o.integer();
  if(l<1||l>r||r>n||d< -x||d>x)reject();diff[l]+=d;diff[r+1]-=d;
 }
 o.finish();vector<long long> tails;tails.reserve(n);long long delta=0;
 for(int i=1;i<=n;i++){delta+=diff[i];long long z=a[i]+delta;
  auto it=lower_bound(tails.begin(),tails.end(),z);if(it==tails.end())tails.push_back(z);else *it=z;
 }
 if(claim!=(long long)tails.size())reject();double low=100.0*claim/n;
 award(low<=60?low:min(100.0,60+log(claim/(0.6*n))));
}
