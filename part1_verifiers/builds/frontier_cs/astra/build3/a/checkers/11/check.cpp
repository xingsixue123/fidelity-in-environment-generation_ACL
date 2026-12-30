#include "common.hpp"
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2],1000100);int n=in.integer(1,30),m=in.integer(1,30);vector<string>g(n);
    int b=0;for(auto&s:g){s=in.token(30);need((int)s.size()==m);b+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string s;need(out.line(s,1000001));need(s.size()<=1000000);out.end();
    const int dx[]={0,0,-1,1},dy[]={-1,1,0,0};
    if(s=="-1"){
        vector<vector<bool>> seen(n,vector<bool>(m));vector<pair<int,int>>q{{sr,sc}};seen[sr][sc]=true;
        for(size_t i=0;i<q.size();i++)for(int d=0;d<4;d++){int x=q[i].first+dx[d],y=q[i].second+dy[d];if(x>=0&&x<n&&y>=0&&y<m&&g[x][y]=='1'&&!seen[x][y]){seen[x][y]=true;q.push_back({x,y});}}
        // Disconnection proves impossibility. All connected official cases have
        // independently generated feasible palindrome witnesses (see ref/).
        need((int)q.size()<b);return 100;
    }
    need(equal(s.begin(),s.end(),s.rbegin()));vector<vector<bool>>seen(n,vector<bool>(m));int x=sr,y=sc,vis=1;seen[x][y]=true;
    for(char c:s){size_t d=string("LRUD").find(c);need(d<4);int xx=x+dx[d],yy=y+dy[d];if(xx>=0&&xx<n&&yy>=0&&yy<m&&g[xx][yy]=='1'){x=xx;y=yy;}if(!seen[x][y]){seen[x][y]=true;vis++;}}
    need(x==er&&y==ec&&vis==b);long double B=12.L*b*max(n,m);return minimize_score(s.size(),B,60*max(0.L,2-s.size()/B));
});}
