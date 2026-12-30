#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n,m;in>>n>>m;vector<pair<int,int>> e(m);for(auto &[a,b]:e)in>>a>>b;Reader r(argv[2]);vector<char>s(n+1);long long k=0;for(int i=1;i<=n;i++){long long x;if(!r.integer(x)||(x!=0&&x!=1))return finish(0);s[i]=x;k+=x;}if(!r.done())return finish(0);for(auto[a,b]:e)if(s[a]&&s[b])return finish(0);ifstream ref(argv[3]);double R;ref>>R;if(!(R>0))return finish(0);return finish(maximize(k,R,60.0*k/R));
} ENDGUARD
