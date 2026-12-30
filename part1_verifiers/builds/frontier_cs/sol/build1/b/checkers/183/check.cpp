#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n,m;if(!(in>>n>>m)||n<1||m<0)reject();
 vector<pair<int,int>> edges;edges.reserve(m);
 for(int i=0;i<m;i++){int u,v;if(!(in>>u>>v))reject();edges.push_back({u,v});}
 Scan o(argv[2]);vector<unsigned char> selected(n+1);int K=0;
 for(int i=1;i<=n;i++){long long x=o.integer();if(x!=0&&x!=1)reject();selected[i]=x;K+=x;}
 o.finish();for(auto [u,v]:edges)if(u<1||u>n||v<1||v>n||selected[u]&&selected[v])reject();
 double R=refreal(argv[3]);if(R<=0)reject();double low=60*K/R;
 award(low<=60?low:min(100.0,60+log(K/R)));
}
