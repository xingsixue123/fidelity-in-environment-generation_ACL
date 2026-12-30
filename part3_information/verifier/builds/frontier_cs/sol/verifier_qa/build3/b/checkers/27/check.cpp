#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);
 long long n=rd(in),m=rd(in),k=rd(out);
 if(!in.ok||!out.ok||n<1||m<1||k<0||k>n*m)return finish(0);
 int rows=min(n,m),cols=max(n,m),words=(cols+63)/64;
 vector<vector<uint64_t>> bits(rows,vector<uint64_t>(words));
 for(long long i=0;i<k;++i){
  long long r=rd(out),c=rd(out);
  if(!out.ok||r<1||r>n||c<1||c>m)return finish(0);
  if(n>m)swap(r,c);
  --r;--c;uint64_t mask=1ULL<<(c%64);
  if(bits[r][c/64]&mask)return finish(0);
  bits[r][c/64]|=mask;
 }
 if(!out.end())return finish(0);
 for(int i=0;i<rows;++i)for(int j=0;j<i;++j){
  int common=0;
  for(int w=0;w<words;++w){common+=__builtin_popcountll(bits[i][w]&bits[j][w]);if(common>1)return finish(0);}
 }
 long double u=min({(long double)n*sqrtl(m)+m,(long double)m*sqrtl(n)+n,(long double)n*m});
 long long U=floorl(u+1e-12L);
 double low=100*min(1.0,max(0.0,(double)k/(1.5*U)));
 return finish(low<=60?low:min(100.0,60+log((double)k/(0.9*U))));
}
