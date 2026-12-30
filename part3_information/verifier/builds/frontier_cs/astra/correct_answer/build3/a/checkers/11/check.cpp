#include "common.h"
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2],1000004);int n=in.integer(1,30),m=in.integer(1,30),b=0;
    vector<string> g(n);for(auto& s:g){s=in.token(30);require(s.size()==size_t(m));b+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string s;require(out.line(s,1000001));require(out.get()==EOF);
    int dr[]={-1,1,0,0},dc[]={0,0,-1,1};
    auto step=[&](int p,int d){int r=p/m+dr[d],c=p%m+dc[d];return r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1'?r*m+c:p;};
    if(s=="-1"){
        vector<char> seen(n*m);vector<int> q{sr*m+sc};seen[q[0]]=1;
        for(size_t i=0;i<q.size();i++)for(int d=0;d<4;d++){int v=step(q[i],d);if(!seen[v]){seen[v]=1;q.push_back(v);}}
        require((int)q.size()!=b);return 100;
    }
    require(s.size()<=1000000);require(equal(s.begin(),s.end(),s.rbegin()));
    vector<char> seen(n*m);int p=sr*m+sc;seen[p]=1;
    for(char c:s){int d=c=='U'?0:c=='D'?1:c=='L'?2:c=='R'?3:-1;require(d>=0);p=step(p,d);seen[p]=1;}
    require(p==er*m+ec&&count(seen.begin(),seen.end(),1)==b);
    long double B=12.L*b*max(n,m);return minimize_score(s.size(),B,60*max(0.L,2-s.size()/B));
});}
