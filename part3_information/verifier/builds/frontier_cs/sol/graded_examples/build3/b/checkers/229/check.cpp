#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]);int n;long long x;if(!(in>>n>>x)){points(0);return 0;}
 vector<long long> a(n+2);for(int i=1;i<=n;i++)in>>a[i];Tokens o(argv[2]);long long claimed;if(!o.integer(claimed)||claimed<1||claimed>n){points(0);return 0;}
 vector<long long> d(n+3);
 for(int i=0;i<10;i++){long long l,r,v;if(!o.integer(l)||!o.integer(r)||!o.integer(v)||l<1||r>n||l>r||v< -x||v>x){points(0);return 0;}d[l]+=v;d[r+1]-=v;}
 if(!o.end()){points(0);return 0;}
 vector<long long> tails;tails.reserve(n);long long add=0;
 for(int i=1;i<=n;i++){add+=d[i];long long v=a[i]+add;auto it=lower_bound(tails.begin(),tails.end(),v);if(it==tails.end())tails.push_back(v);else *it=v;}
 int len=tails.size();if(claimed!=len){points(0);return 0;}points(maxscore(len,0.6*n,100.0*len/n));
}
