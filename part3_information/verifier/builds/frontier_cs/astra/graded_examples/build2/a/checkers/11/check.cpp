#include "common.h"
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2],4*1024*1024);int n=in.integer(1,30),m=in.integer(1,30),b=0;vector<string> g(n);
 for(auto &s:g){s=in.token(30);require(s.size()==(size_t)m);b+=count(s.begin(),s.end(),'1');}
 int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
 string s;require(out.line(s,1000000));out.end();
 int dx[]={0,0,-1,1},dy[]={-1,1,0,0};vector<vector<bool>> vis(n,vector<bool>(m));vis[sr][sc]=true;
 if(s=="-1"){
  vector<pair<int,int>> q{{sr,sc}};for(size_t i=0;i<q.size();i++)for(int d=0;d<4;d++){int x=q[i].first+dx[d],y=q[i].second+dy[d];if(x>=0&&x<n&&y>=0&&y<m&&g[x][y]=='1'&&!vis[x][y]){vis[x][y]=true;q.emplace_back(x,y);}}
  return q.size()<(size_t)b?100:0;
 }
 require(equal(s.begin(),s.end(),s.rbegin()));int x=sr,y=sc,visited=1;
 for(char c:s){int d=string("LRUD").find(c);require(d>=0&&d<4);int u=x+dx[d],v=y+dy[d];if(u>=0&&u<n&&v>=0&&v<m&&g[u][v]=='1'){x=u;y=v;}if(!vis[x][y]){vis[x][y]=true;++visited;}}
 require(x==er&&y==ec&&visited==b);long double B=12.L*b*max(n,m);return score_min(s.size(),B,60*max(0.L,2-s.size()/B));
 });}
