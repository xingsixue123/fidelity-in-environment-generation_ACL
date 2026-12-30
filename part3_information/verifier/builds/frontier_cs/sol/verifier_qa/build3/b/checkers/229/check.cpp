#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);long long x=rd(in);
 if(!in.ok||n<1||x<0)return finish(0);vector<long long>a(n);
 for(auto &v:a){v=rd(in);if(!in.ok)return finish(0);}
 long long claim=rd(out);if(!out.ok||claim<1||claim>n)return finish(0);
 vector<long long> diff(n+1);
 for(int i=0;i<10;++i){
  long long l=rd(out),r=rd(out),d=rd(out);
  if(!out.ok||l<1||r<l||r>n||d< -x||d>x)return finish(0);
  diff[l-1]+=d;diff[r]-=d;
 }
 if(!out.end())return finish(0);
 vector<long long> tails;tails.reserve(n);long long add=0;
 for(int i=0;i<n;++i){add+=diff[i];long long v=a[i]+add;auto it=lower_bound(tails.begin(),tails.end(),v);if(it==tails.end())tails.push_back(v);else *it=v;}
 if((long long)tails.size()!=claim)return finish(0);
 double low=100.0*claim/n;
 return finish(low<=60?low:min(100.0,60+log((double)claim/(0.6*n))));
}
