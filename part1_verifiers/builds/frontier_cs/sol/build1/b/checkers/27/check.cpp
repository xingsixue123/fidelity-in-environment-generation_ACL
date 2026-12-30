#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject(); ifstream in(argv[1]);int n,m; if(!(in>>n>>m))reject();
 Scan o(argv[2]);long long k=o.integer();if(k<0||k>1LL*n*m)reject();
 int minor=min(n,m),major=max(n,m);
 vector<vector<int>> lines(major);
 vector<unsigned char> cell(1LL*n*m,0);
 for(int i=0;i<k;i++){
  long long r=o.integer(),c=o.integer();if(r<1||r>n||c<1||c>m)reject();
  int idx=(r-1)*m+(c-1);if(cell[idx])reject();cell[idx]=1;
  if(n<=m)lines[c-1].push_back(r-1);else lines[r-1].push_back(c-1);
 }
 o.finish();vector<unsigned char> pairseen(minor*minor,0);
 for(auto &v:lines){
  for(size_t i=0;i<v.size();i++)for(size_t j=i+1;j<v.size();j++){
   int a=v[i],b=v[j];int h=a*minor+b;if(pairseen[h])reject();pairseen[h]=1;
  }
 }
 long double u=min({(long double)n*sqrtl(m)+m,(long double)m*sqrtl(n)+n,(long double)n*m});
 long long U=floorl(u+1e-12L);double low=100.0*min(1.0,k/(1.5*U));
 award(low<=60?low:min(100.0,60+log((double)k/(0.9*U))));
}
