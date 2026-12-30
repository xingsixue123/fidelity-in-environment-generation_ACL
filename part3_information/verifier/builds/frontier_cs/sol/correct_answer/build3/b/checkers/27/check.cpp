#include "../common.h"
int main(int argc,char**argv){if(argc<4)return points(0),0; ifstream in(argv[1]);int n,m;if(!(in>>n>>m)||n<1||m<1||1LL*n*m>100000)return points(0),0;
 Tokens o(argv[2]);long long k;if(!o.integer(k)||k<0||k>1LL*n*m)return points(0),0;
 int a=min(n,m),b=max(n,m),w=(b+63)/64;vector<vector<uint64_t>> rows(a,vector<uint64_t>(w));
 for(int i=0;i<k;i++){long long r,c;if(!o.integer(r)||!o.integer(c)||r<1||r>n||c<1||c>m)return points(0),0;if(n>m)swap(r,c);int rr=r-1,cc=c-1;if(rows[rr][cc/64]&(1ULL<<(cc%64)))return points(0),0;rows[rr][cc/64]|=1ULL<<(cc%64);}
 if(!o.end())return points(0),0;
 for(int i=0;i<a;i++)for(int j=i+1;j<a;j++){int cnt=0;for(int z=0;z<w;z++){cnt+=__builtin_popcountll(rows[i][z]&rows[j][z]);if(cnt>=2)return points(0),0;}}
 double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));double L=100*min(1.0,max(0.0,k/(1.5*U)));points(L<=60?L:min(100.0,60+log(k/(0.9*U))));}
