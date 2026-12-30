#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]);int n=in.integer(1,30),m=in.integer(1,30);vector<string> g(n);
    int b=0;for(auto& row:g){row=string(in.next(30));require(int(row.size())==m);for(char c:row){require(c=='0'||c=='1');b+=c=='1';}}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;in.end();
    string s=read_file(a[2],1000002);if(!s.empty()&&s.back()=='\n'){s.pop_back();if(!s.empty()&&s.back()=='\r')s.pop_back();}
    const int dr[]={0,0,-1,1},dc[]={-1,1,0,0};
    if(s=="-1"){
        vector<vector<bool>> vis(n,vector<bool>(m));vector<pair<int,int>> q={{sr,sc}};vis[sr][sc]=true;
        for(size_t i=0;i<q.size();i++)for(int d=0;d<4;d++){int r=q[i].first+dr[d],c=q[i].second+dc[d];
            if(r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1'&&!vis[r][c]){vis[r][c]=true;q.push_back({r,c});}}
        require(int(q.size())<b);return 100.0;
    }
    require(s.size()<=1000000);for(size_t i=0;i<s.size();i++)require(s[i]==s[s.size()-1-i]);
    int r=sr,c=sc,count=1;vector<vector<bool>> vis(n,vector<bool>(m));vis[r][c]=true;
    for(char ch:s){int d=ch=='L'?0:ch=='R'?1:ch=='U'?2:ch=='D'?3:-1;require(d>=0);
        int rr=r+dr[d],cc=c+dc[d];if(rr>=0&&rr<n&&cc>=0&&cc<m&&g[rr][cc]=='1'){r=rr;c=cc;}
        if(!vis[r][c]){vis[r][c]=true;++count;}}
    require(r==er&&c==ec&&count==b);double B=12.0*b*max(n,m);
    return minimizing(s.size(),B,60*max(0.0,2-s.size()/B));
});}
