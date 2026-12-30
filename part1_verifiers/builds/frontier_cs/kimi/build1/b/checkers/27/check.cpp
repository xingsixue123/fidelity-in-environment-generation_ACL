#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);long long n,m;in>>n>>m;Reader r(argv[2]);long long k;if(!r.integer(k)||k<0||k>n*m)return finish(0);
 int nn=n,mm=m;bool trans=nn>mm;if(trans)swap(nn,mm);vector<vector<uint64_t>> bits(nn,vector<uint64_t>((mm+63)/64));vector<int> dummy;
 for(long long z=0;z<k;z++){long long a,b;if(!r.integer(a)||!r.integer(b)||a<1||a>n||b<1||b>m)return finish(0);if(trans)swap(a,b);int x=a-1,y=b-1;if(bits[x][y/64]>>(y%64)&1)return finish(0);bits[x][y/64]|=1ULL<<(y%64);}
 if(!r.done())return finish(0);
 if(nn>1)for(int i=0;i<nn;i++)for(int j=i+1;j<nn;j++){int common=0;for(int w=0;w<(int)bits[i].size();w++){uint64_t x=bits[i][w]&bits[j][w];common+=__builtin_popcountll(x);if(common>=2)return finish(0);}}
 double U=floor(min({(double)n*sqrt((double)m)+m,(double)m*sqrt((double)n)+n,(double)n*m}));double low=100*min(1.0,max(0.0,k/(1.5*U)));return finish(maximize(k,.9*U,low));
} ENDGUARD
