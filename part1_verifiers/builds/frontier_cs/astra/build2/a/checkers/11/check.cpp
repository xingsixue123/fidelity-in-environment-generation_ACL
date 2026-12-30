#include "common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]);int n=in.integer(1,30),m=in.integer(1,30);vector<string>g(n);
    int b=0;for(auto&s:g){s=in.token(30);require(s.size()==size_t(m));for(char c:s){require(c=='0'||c=='1');b+=c=='1';}}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;in.end();
    string s=read_file(a[2],1000004);if(!s.empty()&&s.back()=='\n'){s.pop_back();if(!s.empty()&&s.back()=='\r')s.pop_back();}
    int dr[]={0,0,-1,1},dc[]={-1,1,0,0};vector<vector<bool>>seen(n,vector<bool>(m));
    if(s=="-1") {queue<pair<int,int>>q;q.push({sr,sc});seen[sr][sc]=true;int cnt=0;
        while(!q.empty()){auto [r,c]=q.front();q.pop();++cnt;for(int d=0;d<4;++d){int x=r+dr[d],y=c+dc[d];if(x>=0&&x<n&&y>=0&&y<m&&g[x][y]=='1'&&!seen[x][y]){seen[x][y]=true;q.push({x,y});}}}
        require(cnt<b);return 100.L;
    }
    require(s.size()<=1000000);for(size_t i=0;i<s.size();++i)require(s[i]==s[s.size()-1-i]);
    int r=sr,c=sc,cnt=1;seen[r][c]=true;
    for(char ch:s){size_t d=string("LRUD").find(ch);require(d<4);int x=r+dr[d],y=c+dc[d];if(x>=0&&x<n&&y>=0&&y<m&&g[x][y]=='1'){r=x;c=y;if(!seen[r][c]){seen[r][c]=true;++cnt;}}}
    require(r==er&&c==ec&&cnt==b);long double B=12.L*b*max(n,m);return minimize_score(s.size(),B,60*max(0.L,2-s.size()/B));
});}
