#include "common.hpp"
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int n=in.integer(1,30),m=in.integer(1,30),b=0;vector<string>grid(n);
    for(auto&s:grid){s=in.token(30);need((int)s.size()==m);b+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string moves;need(out.line(moves,1000001));need(moves.size()<=1000000);
    string tail;while(out.line(tail,1))need(tail.empty());
    const int dr[]={0,0,-1,1},dc[]={-1,1,0,0};
    auto step=[&](int r,int c,int d){int rr=r+dr[d],cc=c+dc[d];if(rr>=0&&rr<n&&cc>=0&&cc<m&&grid[rr][cc]=='1')return pair<int,int>{rr,cc};return pair<int,int>{r,c};};
    if(moves=="-1"){
        vector<int>seen(n*m);vector<pair<int,int>>q={{sr,sc}};seen[sr*m+sc]=1;
        for(size_t i=0;i<q.size();++i)for(int d=0;d<4;++d){auto[r,c]=step(q[i].first,q[i].second,d);if(!seen[r*m+c]){seen[r*m+c]=1;q.emplace_back(r,c);}}
        need((int)q.size()!=b);return 100.0;
    }
    need(equal(moves.begin(),moves.end(),moves.rbegin()));
    int r=sr,c=sc;vector<int>seen(n*m);seen[r*m+c]=1;int visited=1;
    for(char ch:moves){int d=ch=='L'?0:ch=='R'?1:ch=='U'?2:ch=='D'?3:-1;if(d>=0)tie(r,c)=step(r,c,d);if(!seen[r*m+c]){seen[r*m+c]=1;++visited;}}
    need(visited==b&&r==er&&c==ec);double B=12.0*b*max(n,m),len=moves.size();return minimizing(len,B,60*max(0.0,2-len/B));
});}
