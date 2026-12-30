#include "common.hpp"
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op,2ull<<20);
    int n=in.integer(1,30),m=in.integer(1,30),blanks=0;
    vector<string> g(n);
    for(auto &s:g){s=in.token(30);require(s.size()==size_t(m));blanks+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string s;require(out.line(s,1000002));require(s.size()<=1000000);
    string extra;while(out.line(extra,1000002))require(extra.empty());
    if(s=="-1"){
        vector<int> vis(n*m);queue<int>q;q.push(sr*m+sc);vis[sr*m+sc]=1;int cnt=0;
        while(!q.empty()) {int a=q.front();q.pop();++cnt;for(auto [dr,dc]:{pair{-1,0},{1,0},{0,-1},{0,1}}){int r=a/m+dr,c=a%m+dc;if(r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1'&&!vis[r*m+c]){vis[r*m+c]=1;q.push(r*m+c);}}}
        require(cnt<blanks);return 100;
    }
    require(equal(s.begin(),s.end(),s.rbegin()));
    vector<bool> vis(n*m);vis[sr*m+sc]=true;int r=sr,c=sc;
    for(char ch:s){int nr=r,nc=c;if(ch=='L')--nc;if(ch=='R')++nc;if(ch=='U')--nr;if(ch=='D')++nr;
        if(nr>=0&&nr<n&&nc>=0&&nc<m&&g[nr][nc]=='1'){r=nr;c=nc;}vis[r*m+c]=true;
    }
    require(r==er&&c==ec&&count(vis.begin(),vis.end(),true)==blanks);
    double b=12.0*blanks*max(n,m);return minimize_score(s.size(),b,60*max(0.0,2-s.size()/b));
}
