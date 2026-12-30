#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;} ifstream in(argv[1]); int n,m; if(!(in>>n>>m)){points(0);return 0;}
 Tokens o(argv[2]); long long k; if(!o.integer(k)||k<0||k>1LL*n*m){points(0);return 0;}
 int rows=min(n,m),cols=max(n,m); vector<vector<int>> cells(rows+1); unordered_set<long long> seen;
 for(int i=0;i<k;i++){long long r,c;if(!o.integer(r)||!o.integer(c)||r<1||r>n||c<1||c>m){points(0);return 0;} if(n>m)swap(r,c); long long key=(r-1)*cols+c;if(!seen.insert(key).second){points(0);return 0;}cells[r].push_back(c);}
 if(!o.end()){points(0);return 0;}
 for(auto &v:cells)sort(v.begin(),v.end());
 for(int r=1;r<=rows;r++)for(int s=1;s<r;s++){
  auto &a=cells[r],&b=cells[s];size_t i=0,j=0;int common=0;
  while(i<a.size()&&j<b.size()){
   if(a[i]==b[j]){if(++common==2){points(0);return 0;}i++;j++;}
   else if(a[i]<b[j])i++;else j++;
  }
 }
 double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));
 double low=100*min(1.0,max(0.0,k/(1.5*U)));points(maxscore(k,0.9*U,low));
}
