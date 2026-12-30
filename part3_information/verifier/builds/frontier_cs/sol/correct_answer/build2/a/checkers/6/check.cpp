#include "../common.hpp"
int main(int argc,char**argv){double total=0;try{
 if(argc!=4)throw 1;Reader in(argv[1],1000000),out(argv[2],2000000);int T;if(!in.num(T)||T<1||T>100)throw 1;
 for(int tc=0;tc<T;tc++){
  int n,m;if(!in.num(n)||!in.num(m)||n<1||n>40||m<0)throw 1;
  bool adj[41][41]={};for(int i=0,a,b;i<m;i++){if(!in.num(a)||!in.num(b))throw 1;adj[a][b]=adj[b][a]=true;}
  int k;if(!out.num(k)||k<1||k>240)throw 1;
  for(int i=0,q;i<k;i++){if(!out.num(q)||q!=k)throw 1;}
  vector<vector<int>> c(k,vector<int>(k));vector<bool> seen(n+1);bool hits[41][41]={};
  for(int i=0;i<k;i++)for(int j=0;j<k;j++){int v;if(!out.num(v)||v<1||v>n)throw 1;c[i][j]=v;seen[v]=true;
   if(i&&v!=c[i-1][j]){int u=c[i-1][j];if(!adj[u][v])throw 1;hits[u][v]=hits[v][u]=true;}
   if(j&&v!=c[i][j-1]){int u=c[i][j-1];if(!adj[u][v])throw 1;hits[u][v]=hits[v][u]=true;}}
  for(int u=1;u<=n;u++){if(!seen[u])throw 1;for(int v=u+1;v<=n;v++)if(adj[u][v]&&!hits[u][v])throw 1;}
  double low=60*max(0.0,(6.0-k/(double)n)/4.5);total+=minimize(k,1.5*n,low);
 }
 if(!out.end())throw 1;points(total/T);
}catch(...){points(0);}}
