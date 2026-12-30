#include "common.hpp"
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    Reader in(a[1]),out(a[2]);int n=in.integer(1,30),m=in.integer(1,30),blank=0;vector<string> grid(n);
    for(string &s:grid){s=in.token(30);require(int(s.size())==m);blank+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string path,tail;require(out.line(path,1000002));require(path.size()<=1000000);
    while(out.line(tail,1000002))require(tail.empty());
    const int dr[]={0,0,-1,1},dc[]={-1,1,0,0};
    auto pass=[&](int r,int c){return r>=0 && r<n && c>=0 && c<m && grid[r][c]=='1';};
    if(path=="-1") {
        vector<char> seen(n*m);vector<int> q={sr*m+sc};seen[q[0]]=1;
        for(size_t i=0;i<q.size();++i){int r=q[i]/m,c=q[i]%m;for(int d=0;d<4;++d){int x=r+dr[d],y=c+dc[d];if(pass(x,y)&&!seen[x*m+y]){seen[x*m+y]=1;q.push_back(x*m+y);}}}
        require(int(q.size())<blank);return 100.0;
    }
    require(equal(path.begin(),path.end(),path.rbegin()));
    vector<char> seen(n*m);int r=sr,c=sc,visited=1;seen[r*m+c]=1;
    for(char ch:path){int d=ch=='L'?0:ch=='R'?1:ch=='U'?2:ch=='D'?3:-1;
        if(d>=0 && pass(r+dr[d],c+dc[d])){r+=dr[d];c+=dc[d];}
        if(!seen[r*m+c]){seen[r*m+c]=1;++visited;}}
    require(r==er && c==ec && visited==blank);double b=12.0*blank*max(n,m);
    return minimizing(path.size(),b,60*max(0.0,2-path.size()/b));
}); }
