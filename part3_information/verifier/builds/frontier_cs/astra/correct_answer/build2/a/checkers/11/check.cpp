#include "../common.hpp"
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]);int n=in.integer(1,30),m=in.integer(1,30);vector<string>g(n);int b=0;
    for(auto&s:g){s=in.token(30);require(s.size()==size_t(m));b+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string raw=read_file(a[2],1000004);auto ls=lines(raw);require(ls.size()<=1);string s=ls.empty()?"":ls[0];
    if(s=="-1"){
        vector<int>vis(n*m);queue<int>q;q.push(sr*m+sc);vis[sr*m+sc]=1;int reached=0;
        while(!q.empty()){int v=q.front();q.pop();++reached;int dr[]={-1,1,0,0},dc[]={0,0,-1,1};for(int d=0;d<4;++d){int r=v/m+dr[d],c=v%m+dc[d];if(r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1'&&!vis[r*m+c]){vis[r*m+c]=1;q.push(r*m+c);}}}
        require(reached<b);return 100.0;
    }
    require(s.size()<=1000000&&equal(s.begin(),s.end(),s.rbegin()));vector<bool>vis(n*m);vis[sr*m+sc]=true;int r=sr,c=sc;
    for(char ch:s){int nr=r,nc=c;if(ch=='U')--nr;else if(ch=='D')++nr;else if(ch=='L')--nc;else if(ch=='R')++nc;else throw Invalid();
        if(nr>=0&&nr<n&&nc>=0&&nc<m&&g[nr][nc]=='1'){r=nr;c=nc;}vis[r*m+c]=true;}
    require(r==er&&c==ec&&count(vis.begin(),vis.end(),true)==b);
    double B=12.0*b*max(n,m);return minimizing(s.size(),B,60*max(0.0,2-s.size()/B));
});}
