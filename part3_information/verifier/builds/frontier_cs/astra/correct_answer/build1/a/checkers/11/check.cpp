#include "common.hpp"
long double solve(char** av) {
    Tokens in(av[1],4096); auto output=lines(read_file(av[2],1000002)); need(output.size()==1);
    const string& s=output[0];
    int n=in.integer(1,30),m=in.integer(1,30); vector<string> g(n);
    int b=0; for(auto& row:g){row=string(in.token()); need((int)row.size()==m); b+=count(row.begin(),row.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    int dr[]={-1,1,0,0},dc[]={0,0,-1,1};
    auto step=[&](int u,int d){int r=u/m+dr[d],c=u%m+dc[d]; return r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1'?r*m+c:u;};
    vector<bool> seen(n*m); int start=sr*m+sc,finish=er*m+ec;
    if(s=="-1") {
        vector<int> todo{start}; seen[start]=true;
        for(size_t i=0;i<todo.size();++i)for(int d=0;d<4;++d){int v=step(todo[i],d); if(!seen[v]){seen[v]=true; todo.push_back(v);}}
        need((int)todo.size()!=b); return 100;
    }
    need(s.size()<=1000000); int u=start,visited=1; seen[u]=true;
    for(size_t i=0;i<s.size();++i) {
        need(s[i]==s[s.size()-1-i]); size_t d=string_view("UDLR").find(s[i]); need(d!=string_view::npos);
        u=step(u,d); if(!seen[u]){seen[u]=true; ++visited;}
    }
    need(u==finish && visited==b); in.finish();
    long double B=12.L*b*max(n,m); return minimize_score(s.size(),B,60*max(0.L,2-s.size()/B));
}
int main(int c,char** v){return run_checker(c,v,solve);}
