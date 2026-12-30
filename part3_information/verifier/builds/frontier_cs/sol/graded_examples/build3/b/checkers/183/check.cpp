#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;} ifstream in(argv[1]),ref(argv[3]);int n,m,R;if(!(in>>n>>m)||!(ref>>R)||R<=0){points(0);return 0;}
 Tokens o(argv[2]); vector<char> sel(n+1);int K=0;
 for(int i=1;i<=n;i++){long long x;if(!o.integer(x)||(x!=0&&x!=1)){points(0);return 0;}sel[i]=x;K+=x;}
 if(!o.end()){points(0);return 0;}
 for(int i=0,u,v;i<m;i++){in>>u>>v;if(sel[u]&&sel[v]){points(0);return 0;}}
 points(maxscore(K,R,60.0*K/R));
}
